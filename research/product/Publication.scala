import java.time.LocalDate
import scala.sys.process.Process
import Decision.*

// Only the disposable cluster created by check.sh and fixed fixture literals.
object Publication:
  def check(target: Result, expected: Result, fresh: Observation): Unit =
    val socket = sys.env("PGHOST")
    val root = java.nio.file.Path.of("target/research").toRealPath()
    require(java.nio.file.Path.of(socket).toRealPath().getParent.getParent == root)
    require(sys.env("PGDATABASE") == "postgres" && target == expected)

    def sql(statement: String, user: String = "postgres"): String =
      Process(Seq("psql", "-XqAt", "-h", socket, "-U", user, "-v", "ON_ERROR_STOP=1",
        "-c", statement)).!!.trim

    require(java.nio.file.Path.of(sql("SHOW data_directory")).toRealPath() ==
      java.nio.file.Path.of(socket).toRealPath())

    def read(table: String, user: String): Option[Result] =
      val row = sql(s"SELECT day,snapshot,revision,events,total FROM $table", user)
      Option.when(row.nonEmpty) {
        val Array(day, snapshot, revision, events, total) = row.split("\\|")
        Result(LocalDate.parse(day), snapshot, revision, events.split(",").filter(_.nonEmpty).toList, total.toLong)
      }

    sql("""CREATE TABLE private_day(day date PRIMARY KEY, snapshot text, revision text,
           events text, total bigint);
           CREATE TABLE finance_day(LIKE private_day INCLUDING ALL);
           ALTER TABLE finance_day ADD COLUMN attempt bigint GENERATED ALWAYS AS IDENTITY;
           GRANT SELECT ON finance_day TO finance""")
    assert(sql("SELECT has_table_privilege('finance','private_day','SELECT')") == "f")
    require((target.events ++ List(target.snapshot, target.revision)).forall(_.matches("[a-zA-Z0-9]+")))
    sql(s"""INSERT INTO private_day VALUES ('${target.day}', '${target.snapshot}',
            '${target.revision}', '${target.events.mkString(",")}', ${target.total})""")
    def visible = read("finance_day", "finance")
    def inspect(retried: Boolean) = DailySales.report.publication.recover(expected,
      fresh.copy(visible = Right(visible), stage = read("private_day", "postgres"),
        alreadyRetried = retried))

    def restart(retried: Boolean): Decision =
      inspect(retried) match
        case Publish =>
          sql("""INSERT INTO finance_day(day,snapshot,revision,events,total)
                 SELECT * FROM private_day ON CONFLICT (day) DO NOTHING""")
          // Ignore the command result. Verify through the finance login.
          inspect(true)
        case decision => decision

    // A restart after staging may publish only when the policy permits it.
    val exhausted = restart(true)
    assert(exhausted.isInstanceOf[Stop] && visible.isEmpty)
    val recovered = restart(false)
    assert(recovered == Verified && visible.contains(expected))
    val repeated = restart(false)
    assert(repeated == Verified && visible.contains(expected))
    // Even an insert suppressed by ON CONFLICT would consume another sequence value.
    assert(sql("SELECT last_value FROM finance_day_attempt_seq") == "1")
    println(s"PostgreSQL: finance verified ${expected.snapshot}. One insert attempt across recovery and restart.")
