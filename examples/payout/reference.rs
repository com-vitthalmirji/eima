// Independent reference for the narrow, unquoted review-v1 input contract.
use std::{collections::BTreeMap, env, fs, process::ExitCode};

fn id_ok(s: &str) -> bool {
    (1..=128).contains(&s.len())
        && s.bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
}

fn cents(s: &str) -> Option<i64> {
    let abs = s.strip_prefix('-').unwrap_or(s);
    let (whole, part) = abs.split_once('.')?;
    if !(1..=7).contains(&whole.len())
        || part.len() != 2
        || !whole
            .bytes()
            .chain(part.bytes())
            .all(|b| b.is_ascii_digit())
    {
        return None;
    }
    let n = whole.parse::<i64>().ok()? * 100 + part.parse::<i64>().ok()?;
    Some(if s.starts_with('-') { -n } else { n })
}

fn lines(text: &str) -> impl Iterator<Item = &str> {
    text.split_terminator('\n')
        .map(|s| s.strip_suffix('\r').unwrap_or(s))
}

type Rows<'a> = BTreeMap<&'a str, (usize, i64)>;

fn batch<'a>(input: &'a str, payout: &str) -> Option<(Rows<'a>, i64)> {
    let mut iter = lines(input);
    if iter.next()? != "automatic_payout_id,balance_transaction_id,currency,net" {
        return None;
    }
    let mut rows = Rows::new();
    let mut total = 0i64;
    for (i, row) in iter.enumerate() {
        let fields: Vec<_> = row.split(',').collect();
        if fields.len() != 4 || fields[0] != payout || !id_ok(fields[1]) || fields[2] != "EUR" {
            return None;
        }
        let value = cents(fields[3])?;
        total = total.checked_add(value)?;
        if rows.insert(fields[1], (i + 2, value)).is_some() {
            return None;
        }
    }
    (!rows.is_empty()).then_some((rows, total))
}

pub fn review(payout: &str, items: &str, approved: &str, deposit: &str) -> Option<(bool, String)> {
    let mut d = lines(deposit);
    if !id_ok(payout) || d.next()? != "payout_id,currency,net" {
        return None;
    }
    let bank = cents(d.next()?.strip_prefix(&format!("{payout},EUR,"))?)?;
    if d.next().is_some() {
        return None;
    }
    let (a, actual) = batch(items, payout)?;
    let (e, expected) = batch(approved, payout)?;
    let ids: std::collections::BTreeSet<_> = a.keys().chain(e.keys()).collect();
    let mut changes = Vec::new();
    for id in ids {
        match (e.get(id), a.get(id)) {
            (Some((i, x)), Some((j, y))) if x != y => {
                changes.push(format!("CHANGED {id} approved:{i}={x} items:{j}={y}"))
            }
            (Some((i, x)), None) => changes.push(format!("MISSING {id} approved:{i}={x}")),
            (None, Some((j, y))) => changes.push(format!("EXTRA {id} items:{j}={y}")),
            _ => {}
        }
    }
    if bank != actual {
        changes.push(format!("GAP deposit={bank} items={actual}"));
    }
    let matched = changes.is_empty();
    let status = if matched { "MATCH" } else { "HOLD" };
    let mut out = format!(
        "{status} {payout} EUR cents | deposit={bank} items={actual} approved={expected} rows={}\n",
        a.len()
    );
    for line in changes {
        out.push_str(&line);
        out.push('\n');
    }
    Some((matched, out))
}

fn main() -> ExitCode {
    use std::io::Write;
    let args: Vec<_> = env::args().skip(1).collect();
    if args.len() != 6 || args[0] != "review-v1" || args[2] != "EUR" {
        eprintln!("INVALID unsupported request");
        return 3.into();
    }
    use std::os::unix::fs::MetadataExt;
    if let (Ok(a), Ok(b)) = (fs::metadata(&args[3]), fs::metadata(&args[4])) {
        if a.dev() == b.dev() && a.ino() == b.ino() {
            eprintln!("INVALID items and approval refer to the same file");
            return 3.into();
        }
    }
    let files: Result<Vec<_>, _> = args[3..].iter().map(fs::read_to_string).collect();
    let Ok(data) = files else {
        eprintln!("ERROR check file access and UTF-8");
        return 4.into();
    };
    let Some((matched, text)) = review(&args[1], &data[0], &data[1], &data[2]) else {
        eprintln!("INVALID payout evidence");
        return 3.into();
    };
    if std::io::stdout().write_all(text.as_bytes()).is_err() {
        return 4.into();
    }
    if matched { ExitCode::SUCCESS } else { 2.into() }
}
