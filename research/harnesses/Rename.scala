import scala.compiletime.{erasedValue, error}
import scala.deriving.Mirror

object Rename:
  case class RevisedEntry(eventId: String, accountId: String, amountCents: Long)

  case class Reordered(accountId: String, eventId: String, amountCents: Long)

  // This fixture fixes field order and types. Only the external names vary.
  case class Keys(event: String, account: String, amount: String):
    def describe: String = s"$event:String, $account:String, $amount:Long"

    def read(row: Map[String, String]): Either[String, Entry] =
      def required(key: String) = row.get(key).toRight(s"missing $key")
      for
        id <- required(event)
        owner <- required(account)
        raw <- required(amount)
        value <- raw.toLongOption.toRight(s"invalid $amount")
      yield Entry(id, owner, value)

  inline def derived[A](using m: Mirror.ProductOf[A]): Keys =
    inline erasedValue[m.MirroredElemTypes] match
      case _: (String, String, Long) =>
        labels[A].map(_.toString) match
          case List(event, account, amount) => Keys(event, account, amount)
          case _ => throw new IllegalArgumentException("Expected three field names")
      case _ => error("Expected two strings and a long")

  val manualOld = Keys(event = "eventId", account = "accountId", amount = "cents")
  val manualNew = Keys(event = "eventId", account = "accountId", amount = "amountCents")
  val derivedOld = derived[Entry]
  val derivedNew = derived[RevisedEntry]

@main def checkRename(): Unit =
  import Rename.*
  val oldRow = sampleRow("first")
  val newRow = (oldRow - "cents").updated("amountCents", "-200")
  val expected = Right(Posting("e1", "a1", -200L, "v1"))

  for (before, after) <- List((manualOld, manualNew), (derivedOld, derivedNew)) do
    assert(before.describe == "eventId:String, accountId:String, cents:Long")
    assert(after.describe == "eventId:String, accountId:String, amountCents:Long")
    assert(before.read(oldRow).flatMap(post(_, "v1")) == expected)
    assert(after.read(newRow).flatMap(post(_, "v1")) == expected)
    assert(before.read(newRow) == Left("missing cents"))
    assert(after.read(oldRow) == Left("missing amountCents"))
    assert(after.read(newRow.updated("amountCents", "bad")) == Left("invalid amountCents"))
    assert(after.read(newRow.updated("amountCents", "0")).flatMap(post(_, "v1")) == Left("zero amount"))
  println(s"Renamed input: ${derivedNew.describe}")
  println("Both readers reject the other version's record")

  // Negative control. Two String fields can trade places without a type error.
  val swapped = derived[Reordered].read(newRow).flatMap(post(_, "v1"))
  assert(swapped == Right(Posting("a1", "e1", -200L, "v1")))
  assert(manualNew.read(newRow).flatMap(post(_, "v1")) == expected)
  println("Position swapped event and account. Explicit keys preserved both.")

  val pinned = derivedNew.copy(amount = "cents")
  assert(pinned.describe == manualOld.describe)
  assert(pinned.read(oldRow).flatMap(post(_, "v1")) == expected)
  assert(pinned.read(newRow) == Left("missing cents"))
  println("Pinned external name preserved the old input contract")
