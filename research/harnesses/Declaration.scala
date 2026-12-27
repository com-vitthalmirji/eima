//> using scala 3.10.1

import scala.compiletime.constValueTuple
import scala.compiletime.testing.typeCheckErrors
import scala.deriving.Mirror

case class Entry(eventId: String, accountId: String, cents: Long)

// Both the offline checks and the database worker consume the same wire records.
def sampleRow(sample: String): Map[String, String] =
  val first = Map("eventId" -> "e1", "accountId" -> "a1", "cents" -> "-200")
  sample match
    case "first"    => first
    case "second"   => first ++ Map("eventId" -> "e2", "cents" -> "500")
    case "conflict" => first.updated("cents", "100")
    case "other-account" => first.updated("accountId", "a2")

inline def labels[A](using m: Mirror.ProductOf[A]) =
  constValueTuple[m.MirroredElemLabels].toList

// This fixture has a fixed wire format. Only field labels are derived.
def decode(fields: Map[String, String]): Either[String, Entry] =
  for
    event <- fields.get("eventId").toRight("missing eventId")
    account <- fields.get("accountId").toRight("missing accountId")
    cents <- fields.get("cents").flatMap(_.toLongOption).toRight("invalid cents")
  yield Entry(event, account, cents)

// This experiment publishes one immutable posting per accepted event.
case class Posting(eventId: String, accountId: String, cents: Long, revision: String)

def post(entry: Entry, revision: String): Either[String, Posting] =
  if entry.cents == 0 then Left("zero amount")
  else Right(Posting(entry.eventId, entry.accountId, entry.cents, revision))

enum Evidence:
  case Unknown, Absent
  case Stored(posting: Posting)

enum Action:
  case InsertOnce, Acknowledge, Stop

// Absence permits only a conditional insert. An unavailable read proves nothing.
def decide(expected: Posting, evidence: Evidence, attemptsLeft: Int): Action =
  evidence match
    case Evidence.Absent if attemptsLeft > 0 => Action.InsertOnce
    case Evidence.Stored(actual) if actual == expected => Action.Acknowledge
    case _ => Action.Stop

@main def investigate(): Unit =
  val names = labels[Entry]
  assert(names == List("eventId", "accountId", "cents"))
  println(s"Derived fields: ${names.mkString(", ")}")

  val errors = typeCheckErrors("""
    val amount: Entry => Long = _.cents
    val render: String => String = _.trim
    amount.andThen(render)
  """)
  assert(errors.size == 1 && errors.head.message.contains("Long") &&
    errors.head.message.contains("String"), errors)
  println("Compiler rejected Long output connected to String input")

  val row = sampleRow("first")
  assert(decode(row.updated("cents", "unknown")) == Left("invalid cents"))
  assert(decode(row - "eventId") == Left("missing eventId"))
  println("Decoder rejected invalid cents and missing eventId")

  val first = Entry("e1", "a1", -200L)
  assert(decode(row) == Right(first))
  val acceptsCharge: Entry => Boolean = _.cents > 0
  val expected = Posting("e1", "a1", -200L, "v1")
  assert(!acceptsCharge(first) && post(first, "v1") == Right(expected))
  assert(post(first.copy(cents = 0), "v1") == Left("zero amount"))
  println("Same -200 cents: charge rejected, signed ledger entry accepted")

  val second = decode(sampleRow("second")).toOption.get
  val deliveries = List(first, second, first)
  val byEvent = deliveries.distinctBy(_.eventId)
  val byAccount = deliveries.distinctBy(_.accountId)
  assert(byEvent == List(first, second) && byAccount == List(first))
  println(s"Retained from 3 deliveries: eventId=${byEvent.size}, accountId=${byAccount.size}")

  assert(decide(expected, Evidence.Unknown, 1) == Action.Stop)
  assert(decide(expected, Evidence.Absent, 0) == Action.Stop)
  assert(decide(expected, Evidence.Absent, 1) == Action.InsertOnce)
  assert(decide(expected, Evidence.Stored(expected), 0) == Action.Acknowledge)
  assert(decide(expected, Evidence.Stored(expected.copy(cents = 1)), 1) == Action.Stop)
  assert(decide(expected, Evidence.Stored(expected.copy(accountId = "a2")), 1) == Action.Stop,
    "A different account under the same event ID must stop delivery")
  assert(decide(expected, Evidence.Stored(expected.copy(revision = "v2")), 1) == Action.Stop)
  println("Recovery: unknown, exhausted, conflicting or changed revision -> stop")
  println("Recovery: absent with budget -> insert once, exact match -> acknowledge")
