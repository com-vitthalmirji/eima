use datafusion::{
    arrow::{
        array::Int64Array,
        datatypes::{DataType, Field, Schema},
    },
    physical_plan::{collect, displayable},
    prelude::*,
};
use std::time::Instant;

#[tokio::main(worker_threads = 4)]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    let (format, stage) = (&args[1], &args[2]);
    let ctx = SessionContext::new_with_config(SessionConfig::new().with_target_partitions(4));
    let schema = Schema::new(
        ["event", "payout", "cents", "eligible"]
            .map(|n| Field::new(n, DataType::Int64, true))
            .to_vec(),
    );
    if format == "csv" {
        ctx.register_csv(
            "events",
            "events.csv",
            CsvReadOptions::new().has_header(false).schema(&schema),
        )
        .await?;
    } else {
        ctx.register_parquet("events", "events.parquet", ParquetReadOptions::default())
            .await?;
    }
    if stage == "joined" {
        ctx.register_parquet("fees", "fees.parquet", ParquetReadOptions::default())
            .await?;
    }
    let sql = std::fs::read_to_string(format!("{stage}.sql"))?;
    let plan = ctx.sql(&sql).await?.create_physical_plan().await?;
    eprintln!("{}", displayable(plan.as_ref()).indent(false));
    let start = Instant::now();
    let batches = collect(plan, ctx.task_ctx()).await?;
    eprintln!("execution_us {}", start.elapsed().as_micros());
    let mut rows = vec![];
    for batch in batches {
        for row in 0..batch.num_rows() {
            let value = |i| {
                let col = batch
                    .column(i)
                    .as_any()
                    .downcast_ref::<Int64Array>()
                    .unwrap();
                assert!(!datafusion::arrow::array::Array::is_null(col, row));
                col.value(row)
            };
            rows.push((value(0), value(1), value(2)));
        }
    }
    rows.sort_unstable();
    for (key, n, total) in rows {
        println!("{key},{n},{total}");
    }
    Ok(())
}
