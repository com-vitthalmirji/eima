import scala.compiletime.{erasedValue, error}
import scala.compiletime.testing.typeCheckErrors
import scala.deriving.Mirror
import scala.sys.process.Process

object Comparison:
  case class Event(id: Int, exit: String)
  case class V1(events: Long)
  case class V2(events: Long, bounces: Long)
  case class Wrong(events: Long, bounces: String)
  type Row = List[(String, Long)]

  // The input is one sealed day for one product. Count identical repeats once.
  def count(rows: List[Event]): V2 =
    val distinct = rows.distinct
    require(distinct.map(_.id).distinct.size == distinct.size, "conflicting event")
    V2(distinct.size.toLong, distinct.count(_.exit == "bounce").toLong)

  def encode(names: List[String], value: Product): Row =
    val values = value.productIterator.map {
      case n: Long if n >= 0 => n
      case _ => throw new IllegalArgumentException("Expected a nonnegative Long")
    }.toList
    require(names.size == values.size && names.distinct == names)
    names.zip(values)

  // Ordinary Scala can already supply field names from a computed result.
  def native(value: Product): Row = encode(value.productElementNames.toList, value)

  // Extend the existing label helper for this flat, count-only report.
  case class Contract[A <: Product](names: List[String]):
    def write(value: A): Row = encode(names, value)

  inline def counts[T <: Tuple]: Unit = inline erasedValue[T] match
    case _: EmptyTuple => ()
    case _: (Long *: tail) => counts[tail]
    case _ => error("Expected Long fields")

  inline def contract[A <: Product](using m: Mirror.ProductOf[A]): Contract[A] =
    counts[m.MirroredElemTypes]
    Contract[A](labels[A].map(_.toString))

  def explain(names: List[String], retries: Int): String =
    s"Publish ${names.mkString(",")} with $retries retry after a verified absence"

  case class Report[A <: Product](output: Contract[A], calculate: List[Event] => A, retries: Int):
    def plan: String = explain(output.names, retries)
    def prepare(rows: List[Event]): Row = output.write(calculate(rows))

  val rejected = typeCheckErrors("Comparison.contract[Comparison.Wrong]")

  def prepare(path: String, input: List[Event]): (Row, String, Int) =
    val retries = 1
    path match
      case "native" =>
        val row = native(count(input))
        (row, explain(row.map(_._1), retries), retries)
      case "contract" =>
        val output = contract[V2]
        (output.write(count(input)), explain(output.names, retries), retries)
      case "report" =>
        val report = Report(contract[V2], count, retries)
        (report.prepare(input), report.plan, report.retries)
      case _ => throw new IllegalArgumentException(path)

  def decide(actual: String, expected: String, permitted: Boolean, remaining: Int): String =
    if actual == expected then "verified"
    else if actual.isEmpty && permitted && remaining > 0 then "write"
    else "stop"

@main def compareReports(path: String, phase: String, ids: String): Unit =
  import Comparison.*
  val socket = java.nio.file.Path.of(sys.env("PGHOST")).toRealPath()
  require(socket.getParent.getParent == java.nio.file.Path.of("target/research").toRealPath())
  def sql(statement: String, user: String = "postgres"): String =
    Process(Seq("psql", "-XqAt", "-h", socket.toString, "-U", user, "-d", "postgres",
      "-v", "ON_ERROR_STOP=1", "-c", statement)).!!.trim
  require(java.nio.file.Path.of(sql("SHOW data_directory")).toRealPath() == socket)

  val accepted = ids.split(",").toList.map(_.toInt)
  require(accepted == (1 to 10).toList)
  val rows = accepted.map(i => Event(i, if i == 1 || i == 10 then "bounce" else "disable"))
  val (row, plan, retries) = prepare(path, rows :+ rows.head)
  val expected = List("events" -> 10L, "bounces" -> 2L)
  require(row == expected && plan == "Publish events,bounces with 1 retry after a verified absence")
  require(prepare(path, rows.reverse)._1 == expected)
  require(prepare(path, rows.dropRight(1))._1 != expected)
  require(scala.util.Try(prepare(path, rows :+ Event(1, "disable"))).isFailure)
  require(rejected.exists(_.message.contains("Expected Long fields")))
  require(scala.util.Try(native(Wrong(10, "2"))).isFailure)
  require(contract[V1].names == List("events") && native(V1(10)) == List("events" -> 10L))

  val fields = row.map(_._1).mkString(",")
  val values = row.map(_._2).mkString(",")
  val shape = sql("""SELECT string_agg(column_name || ':' || data_type, ',' ORDER BY ordinal_position)
    FROM information_schema.columns WHERE table_schema='public' AND table_name='trial'
    AND column_name NOT IN ('slot','attempt')""")
  val required = row.map(_._1 + ":bigint").mkString(",")
  if phase == "before" then
    require(shape == "events:bigint" && shape != required)
    println(s"$path rejected the old schema")
  else
    require(shape == required)
    val observed = sql(s"SELECT $fields FROM trial", "finance")
    val remaining = if phase == "spent" then 0 else retries
    val decision = decide(observed, row.map(_._2).mkString("|"), phase != "denied", remaining)
    phase match
      case "denied" | "spent" | "wrong" => require(decision == "stop")
      case "staged" | "committed" | "retry" =>
        require(decision == "write")
        val end = if phase == "staged" then "" else "COMMIT"
        sql(s"BEGIN; INSERT INTO trial ($fields) VALUES ($values) ON CONFLICT DO NOTHING; $end")
        if phase != "retry" then Runtime.getRuntime.halt(75)
      case "readback" => require(decision == "verified")
      case _ => throw new IllegalArgumentException(phase)
    println(s"$path $phase $decision")
