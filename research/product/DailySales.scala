import java.time.{Instant, LocalTime}
import scala.concurrent.duration.*

object DailySales:
  case class Payment(eventId: String, paidAt: Instant, currency: String, cents: Long)

  def net(payments: List[Payment]): Either[String, Long] =
    val total = payments.map(p => BigInt(p.cents)).sum
    if payments.exists(p => p.currency != "EUR" || p.cents == 0) then Left("Expected nonzero EUR payments")
    else Either.cond(total.isValidLong, total.toLong, "Total outside Long range")

  val report = DailyReport[Payment](
    source = "payments.v1", destination = "finance.daily_net_sales.v1",
    eventTime = _.paidAt, identity = _.eventId, calculate = net,
    revision = "v1", owner = "Finance", dueUtc = LocalTime.of(7, 0),
    publication = VerifiedDay(retryWithin = 5.minutes)
  )
