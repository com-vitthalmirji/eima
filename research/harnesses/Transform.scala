import scala.compiletime.testing.typeCheckErrors
import Roles.*

object Transform:
  enum Rule(val description: String):
    case Signed extends Rule("Reject zero")
    case Charge extends Rule("Require positive")

    def validate(amount: Long): Either[String, Unit] = this match
      case Signed => Either.cond(amount != 0, (), "zero amount")
      case Charge => Either.cond(amount > 0, (), "nonpositive charge")

  // The same input contract supplies both the external key and the reader.
  case class Ledger(input: Transition, rule: Rule, revision: String):
    def explain: String =
      s"${input.describe} ${rule.description}. Publish Posting $revision keyed by ${input.current.event}."

    def plain(row: Map[String, String]): Either[String, Posting] =
      for
        entry <- input.decodeInput(row)
        _ <- rule.validate(entry.cents)
      yield Posting(entry.eventId, entry.accountId, entry.cents, revision)

    def typed(row: Map[String, String]): Either[String, Posting] =
      input.decodeInput(row).map(asCurrent).flatMap(toPosting(_, rule, revision)).map(_.external)

  def asCurrent(entry: Entry): Current =
    Current(EventId(entry.eventId), AccountId(entry.accountId), Cents(entry.cents))

  case class TypedPosting(event: EventId, account: AccountId, amount: Cents, revision: String):
    def external: Posting = Posting(event.value, account.value, amount.value, revision)

  def toPosting(entry: Current, rule: Rule, revision: String): Either[String, TypedPosting] =
    rule.validate(entry.amountCents.value).map { _ =>
      TypedPosting(entry.eventId, entry.accountId, entry.amountCents, revision)
    }

  val named = Ledger(Transition(Rename.manualNew, "cents"), Rule.Signed, "v1")
  val derived = Ledger(Transition(keys[Current], "cents"), Rule.Signed, "v1")

@main def checkTransform(): Unit =
  import Transform.*
  val first = sampleRow("first")
  val current = (first - "cents").updated("amountCents", "-200")
  val expected = Posting("e1", "a1", -200L, "v1")
  val plan = "eventId:String, accountId:String, amountCents:Long. Exactly one of amountCents or cents required. Reject zero. Publish Posting v1 keyed by eventId."
  assert(named.explain == plan && derived.explain == plan)
  for run <- List(named.plain, named.typed, derived.typed) do
    assert(run(first) == Right(expected))
    assert(run(current) == Right(expected))
    assert(run(sampleRow("second")) == Right(Posting("e2", "a1", 500L, "v1")))
    assert(run(first - "eventId") == Left("missing eventId"))
    assert(run(first.updated("cents", "bad")) == Left("invalid cents"))
    assert(run(first.updated("cents", "0")) == Left("zero amount"))
    assert(run(current.updated("cents", "500")) == Left("both amountCents and cents"))
    assert(run(first).map(decide(_, Evidence.Stored(expected), 0)) == Right(Action.Acknowledge))
    assert(run(sampleRow("other-account")).map(decide(_, Evidence.Stored(expected), 1)) == Right(Action.Stop))

  for ledger <- List(named, derived) do
    val charge = ledger.copy(rule = Rule.Charge)
    assert(charge.explain == plan.replace("Reject zero", "Require positive"))
    for run <- List(charge.plain, charge.typed) do
      assert(run(first) == Left("nonpositive charge"))
      assert(run(sampleRow("second")) == Right(Posting("e2", "a1", 500L, "v1")))

  case class Alternate(sourceId: EventId, accountId: AccountId, amountCents: Cents)
  val alternate = derived.copy(input = Transition(keys[Alternate], "cents"))
  assert(alternate.explain == plan.replace("eventId", "sourceId"))
  assert(alternate.typed(first) == Left("missing sourceId"))
  assert(alternate.typed((first - "eventId").updated("sourceId", "e1")) == Right(expected))

  val next = derived.copy(revision = "v2")
  assert(next.explain == plan.replace("v1", "v2"))
  assert(next.typed(first) == Right(expected.copy(revision = "v2")))
  assert(next.typed(first).map(decide(_, Evidence.Stored(expected), 1)) == Right(Action.Stop))

  // Same mistaken argument order, with and without distinct ID types.
  val raw = Entry("e1", "a1", -200L)
  val swapped = Posting(raw.accountId, raw.eventId, raw.cents, "v1")
  assert(swapped == Posting("a1", "e1", -200L, "v1"))
  val errors = typeCheckErrors("""
    import Roles.*
    val row = Current(EventId("e1"), AccountId("a1"), Cents(-200L))
    Transform.TypedPosting(row.accountId, row.eventId, row.amountCents, "v1")
  """)
  assert(errors.exists(e => e.message.contains("AccountId") && e.message.contains("EventId")), errors)

  // A conversion from strings can still assign the wrong roles.
  val wrong = Current(EventId(raw.accountId), AccountId(raw.eventId), Cents(raw.cents))
  assert(toPosting(wrong, Rule.Signed, "v1").map(_.external) == Right(swapped))
  println(derived.explain)
  println("Swapped IDs compiled at the string boundary and failed inside the typed transformation.")
