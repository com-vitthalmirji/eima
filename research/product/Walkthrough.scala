import java.time.{Instant, LocalDate}
import scala.concurrent.duration.*
import scala.io.Source
import scala.util.Using
import DailySales.*
import Decision.*

object Walkthrough:
  val day = LocalDate.parse("2026-12-25")
  val sale = Payment("A", Instant.parse("2026-12-25T00:00:00Z"), "EUR", 1200)
  val refund = Payment("B", Instant.parse("2026-12-25T23:59:59Z"), "EUR", -200)
  val tomorrow = sale.copy(eventId = "C", paidAt = Instant.parse("2026-12-26T00:00:00Z"))

  // Finance's examples are maintained independently of the calculation.
  def example(snapshot: String): (Map[String, Payment], Result) =
    val lines = Using.resource(Source.fromFile("research/harnesses/finance.csv"))(
      _.getLines().drop(1).map(_.split(",")).filter(_(1) == snapshot).toList)
    require(lines.size == 1 && lines.head.length == 5, s"Expected one finance example for $snapshot")
    val Array(date, version, net, a, b) = lines.head
    val manifest = Map("A" -> sale.copy(cents = a.toLong), "B" -> refund.copy(cents = b.toLong))
    (manifest, Result(LocalDate.parse(date), version, "v1", List("A", "B"), net.toLong))

  def run(database: Boolean): Unit =
    val (manifest, expected) = example("s17")
    val rows = List(sale, sale, refund, tomorrow)
    def prepare(input: List[Payment]) = report.prepare(day, "s17", input, Some(manifest))
    val target = prepare(rows).toOption.get
    assert(target == expected && prepare(rows.reverse) == Right(target))
    assert(prepare(rows :+ sale.copy(cents = 1250)) == Left("Conflicting event"))
    assert(prepare(List(sale.copy(cents = 1300), refund.copy(cents = -300))) == Left("Manifest mismatch"))
    assert(prepare(List(sale)) == Left("Manifest mismatch"))
    assert(prepare(List(sale.copy(eventId = " "))) == Left("Blank identity"))
    assert(report.prepare(day, "s17", rows, None) == Left("Unsealed input"))
    assert(net(List(sale.copy(currency = "USD"))).isLeft)
    assert(net(List(sale.copy(cents = 0))).isLeft)
    assert(net(List(sale.copy(cents = Long.MaxValue), sale)).isLeft)
    val empty = report.prepare(day, "empty", List(tomorrow), Some(Map.empty))
    assert(empty == Right(Result(day, "empty", "v1", Nil, 0)))
    println(report.explain(day, "s17"))
    println(s"Verified fixture: ${target.events.mkString(",")} -> ${target.total} cents")

    val fresh = Observation(Right(None), Some(target), 4.minutes, alreadyRetried = false,
      permitted = true, withinBudget = true, conditional = true)
    def recover(obs: Observation) = report.publication.recover(target, obs)
    assert(recover(fresh) == Publish)
    assert(recover(fresh.copy(visible = Right(Some(target.copy(total = 0))))).isInstanceOf[Stop])
    assert(recover(fresh.copy(visible = Right(Some(target.copy(events = List("A")))))).isInstanceOf[Stop])
    assert(recover(fresh.copy(visible = Right(Some(target.copy(revision = "v2"))))).isInstanceOf[Stop])
    for blocked <- List(fresh.copy(conditional = false), fresh.copy(permitted = false),
        fresh.copy(alreadyRetried = true), fresh.copy(withinBudget = false),
        fresh.copy(elapsed = 5.minutes), fresh.copy(stage = None),
        fresh.copy(stage = Some(target.copy(total = 0))),
        fresh.copy(visible = Left("Unreadable"))) do
      assert(recover(blocked).isInstanceOf[Stop])
    assert(recover(fresh.copy(visible = Right(Some(target)), alreadyRetried = true)) == Verified)
    val shorter = report.copy(publication = VerifiedDay(2.minutes))
    assert(shorter.explain(day, "s17").contains("2 minutes"))
    assert(shorter.publication.recover(target, fresh).isInstanceOf[Stop])
    println("At minute four: five-minute policy permits recovery, two-minute policy stops.")
    println(s"Append-only target: ${recover(fresh.copy(conditional = false))}")

    val (correctedManifest, correction) = example("s18")
    val changed = List(sale.copy(cents = 1300), refund.copy(cents = -300))
    assert(report.prepare(day, "s18", changed, Some(correctedManifest)) == Right(correction))
    val review = report.publication.recover(correction, fresh.copy(
      stage = Some(correction), visible = Right(Some(target))))
    assert(review.isInstanceOf[Stop] && correction.total == target.total)
    println(s"Same total, changed snapshot: $review")
    if database then Publication.check(target, expected, fresh)

@main def salesDemo(args: String*): Unit =
  require(args.isEmpty || args == Seq("--fixture-db"))
  Walkthrough.run(args.nonEmpty)
