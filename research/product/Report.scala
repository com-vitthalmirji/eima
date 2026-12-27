//> using scala 3.10.1
import java.time.{Instant, LocalDate, LocalTime, ZoneOffset}
import scala.concurrent.duration.*

// One sealed UTC day. Reject conflicting events and require an independent
// manifest before releasing a single signed Long result.
case class DailyReport[A](
    source: String, destination: String, eventTime: A => Instant,
    identity: A => String, calculate: List[A] => Either[String, Long],
    revision: String, owner: String, dueUtc: LocalTime, publication: VerifiedDay
):
  def explain(day: LocalDate, snapshot: String): String =
    s"""$source [$day UTC, $snapshot] -> $destination ($revision)
       |Count identical events once. Block conflicts and incomplete evidence.
       |Stage privately, verify, then publish conditionally. Review replacements.
       |One retry within ${publication.retryWithin}. Owner: $owner. Due ${day.plusDays(1)} $dueUtc UTC.
       |Offline: access, cost and destination capabilities unknown.""".stripMargin

  def prepare(day: LocalDate, snapshot: String, rows: List[A],
              manifest: Option[Map[String, A]]): Either[String, Result] =
    val selected = rows.filter(r => eventTime(r).atOffset(ZoneOffset.UTC).toLocalDate == day)
    val groups = selected.groupBy(identity)
    val events = groups.view.mapValues(_.head).toMap
    for
      _ <- Either.cond(!groups.keys.exists(_.isBlank), (), "Blank identity")
      _ <- Either.cond(!groups.values.exists(_.distinct.size > 1), (), "Conflicting event")
      expected <- manifest.toRight("Unsealed input")
      _ <- Either.cond(events == expected, (), "Manifest mismatch")
      ordered = events.toList.sortBy(_._1)
      total <- calculate(ordered.map(_._2))
    yield Result(day, snapshot, revision, ordered.map(_._1), total)

case class Result(day: LocalDate, snapshot: String, revision: String, events: List[String], total: Long)
case class Observation(visible: Either[String, Option[Result]], stage: Option[Result],
                       elapsed: FiniteDuration, alreadyRetried: Boolean,
                       permitted: Boolean, withinBudget: Boolean, conditional: Boolean)

enum Decision:
  case Verified, Publish
  case Stop(reason: String)

// A retry needs fresh evidence. No decision here performs a write.
case class VerifiedDay(retryWithin: FiniteDuration):
  import Decision.*
  def recover(target: Result, observed: Observation): Decision =
    import observed.*
    visible match
      case Left(reason) => Stop(reason)
      case Right(Some(row)) if row == target => Verified
      case Right(Some(_)) => Stop("Conflict or correction requires review")
      case Right(None) if !conditional => Stop("Conditional publication unavailable")
      case Right(None) if !permitted || !withinBudget => Stop("Authority or budget missing")
      case Right(None) if elapsed < Duration.Zero || elapsed >= retryWithin || alreadyRetried =>
        Stop("Recovery window or attempt exhausted")
      case Right(None) if !stage.contains(target) => Stop("Stage mismatch")
      case Right(None) => Publish
