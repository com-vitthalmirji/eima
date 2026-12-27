import scala.compiletime.{constValue, erasedValue, error}
import scala.compiletime.testing.typeCheckErrors
import scala.deriving.Mirror
import Rename.Keys

object Roles:
  case class EventId(value: String)
  case class AccountId(value: String)
  case class Cents(value: Long)

  case class Current(eventId: EventId, accountId: AccountId, amountCents: Cents)
  case class Moved(amountCents: Cents, accountId: AccountId, eventId: EventId)

  // Each role must occur once among the three fields.
  inline def key[Role, Types <: Tuple, Names <: Tuple]: String =
    inline erasedValue[Types] match
      case _: EmptyTuple => error("Missing ledger role. Expected EventId, AccountId and Cents")
      case _: (Role *: tail) => constValue[Tuple.Head[Names]].toString
      case _: (head *: tail) => key[Role, tail, Tuple.Tail[Names]]

  inline def keys[A](using m: Mirror.ProductOf[A]): Keys =
    inline if constValue[Tuple.Size[m.MirroredElemTypes]] == 3 then
      Keys(
        key[EventId, m.MirroredElemTypes, m.MirroredElemLabels],
        key[AccountId, m.MirroredElemTypes, m.MirroredElemLabels],
        key[Cents, m.MirroredElemTypes, m.MirroredElemLabels]
      )
    else error("Expected exactly three ledger fields")

  // During migration the producer must supply exactly one amount key.
  case class Transition(current: Keys, previousAmount: String):
    require(!Set(current.event, current.account, current.amount).contains(previousAmount))

    def describe: String =
      s"${current.describe}. Exactly one of ${current.amount} or $previousAmount required."

    def read(row: Map[String, String]): Either[String, Posting] =
      decodeInput(row).flatMap(post(_, "v1"))

    def decodeInput(row: Map[String, String]): Either[String, Entry] =
      val amount = current.amount
      (row.contains(amount), row.contains(previousAmount)) match
        case (true, false) => current.read(row)
        case (false, true) => current.copy(amount = previousAmount).read(row)
        case (true, true)  => Left(s"both $amount and $previousAmount")
        case _             => Left(s"missing $amount or $previousAmount")

@main def checkRoles(): Unit =
  import Roles.*
  val oldRow = sampleRow("first")
  val base = oldRow - "cents"
  val newRow = base.updated("amountCents", "-200")
  val expected = Posting("e1", "a1", -200L, "v1")
  val manual = Transition(Rename.manualNew, "cents")
  val current = Transition(keys[Current], "cents")
  val moved = Transition(keys[Moved], "cents")
  assert(current == manual && moved == manual, (manual, current, moved))
  assert(current.describe ==
    "eventId:String, accountId:String, amountCents:Long. Exactly one of amountCents or cents required.")
  // Negative control. Unique roles can still be assigned to the wrong fields.
  case class Wrong(eventId: AccountId, accountId: EventId, amountCents: Cents)
  val wrong = Transition(keys[Wrong], "cents")
  assert(wrong.read(newRow) == Right(Posting("a1", "e1", -200L, "v1")))
  for reader <- List(manual, current, moved) do
    assert(reader.read(oldRow) == Right(expected))
    assert(reader.read(newRow) == Right(expected))
    assert(reader.read(sampleRow("second")) == Right(Posting("e2", "a1", 500L, "v1")))
    assert(reader.read(base) == Left("missing amountCents or cents"))
    for value <- List("-200", "500", "bad") do
      assert(reader.read(oldRow.updated("amountCents", value)) == Left("both amountCents and cents"))
    for name <- List("cents", "amountCents") do
      assert(reader.read(base.updated(name, "bad")) == Left(s"invalid $name"))
      assert(reader.read(base.updated(name, "0")) == Left("zero amount"))
  val errors = typeCheckErrors("""
    import Roles.*
    case class Duplicate(eventId: EventId, accountId: EventId, amountCents: Cents)
    keys[Duplicate]
  """)
  assert(errors.exists(_.message.contains("Missing ledger role")), errors)
  println("Incorrect but unique roles compiled and swapped the IDs")
  println(current.describe)
  println("Named and typed keys agree across reorder and replay. Duplicate role rejected at compile time.")
