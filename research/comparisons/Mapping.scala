//> using scala 3.10.1
//> using dep io.circe::circe-parser:0.14.17
//> using dep io.scalaland::chimney:2.1.3

import io.circe.Decoder
import io.circe.parser.decode
import io.scalaland.chimney.dsl.*
import scala.compiletime.testing.typeCheckErrors

case class Payment(accountId: String, eventId: String, amountCents: Long) derives Decoder
case class LedgerRow(eventId: String, accountId: String, cents: Long)

def mapPayment(payment: Payment): LedgerRow =
  payment.into[LedgerRow].withFieldRenamed(_.amountCents, _.cents).transform

object Identity:
  opaque type Event = String
  opaque type Account = String
  def event(value: String): Event = value
  def account(value: String): Account = value
  def accept(event: Event): Event = event
  // Both aliases are transparent in their defining scope.
  def misplaced(account: Account): Event = account

@main def compareMapping(): Unit =
  val current = """{"eventId":"e1","accountId":"a1","amountCents":-200}"""
  val old = current.replace("amountCents", "cents")
  val both = current.dropRight(1) + ""","cents":500}"""
  val expected = LedgerRow("e1", "a1", -200)
  assert(decode[Payment](current).map(mapPayment) == Right(expected))
  assert(decode[Payment](old).isLeft)
  assert(decode[Payment](both).map(mapPayment) == Right(expected))
  assert(decode[Payment](current.replace("-200", "0")).isRight)
  assert(decode[Payment](current.replace("e1", "")).isRight)
  val names = typeCheckErrors("Payment(\"a1\", \"e1\", 1L).transformInto[LedgerRow]")
  assert(names.exists(_.message.contains("cents")), names)
  val ids = typeCheckErrors("""Identity.accept(Identity.account("a1"))""")
  assert(ids.exists(e => e.message.contains("Account") && e.message.contains("Event")), ids)
  println("Reordered fields mapped. Old input rejected. Extra alias, zero and empty ID accepted.")
  println("Unmapped rename and cross-role call rejected. Defining scope allowed the swap.")
