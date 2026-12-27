import scala.sys.process.Process

// Only fixed synthetic inputs can reach SQL. The launcher owns a private socket.
@main def deliver(socket: String, sample: String, interrupt: String): Unit =
  val expected = decode(sampleRow(sample)).flatMap(post(_, "v1")).toOption.get

  def sql(statement: String): String =
    Process(Seq("psql", "-XqAt", "-h", socket, "-p", "5432", "-U", "postgres",
      "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-c", statement)).!!.trim

  def observe(): Evidence =
    val row = sql(s"SELECT account_id, cents, revision FROM ledger WHERE event_id = '${expected.eventId}'")
    if row.isEmpty then Evidence.Absent
    else
      val Array(account, cents, revision) = row.split("\\|", -1)
      Evidence.Stored(Posting(expected.eventId, account, cents.toLong, revision))

  val initial = decide(expected, observe(), 1)
  val result = if initial == Action.InsertOnce then
    val values = s"('${expected.eventId}', '${expected.accountId}', ${expected.cents}, '${expected.revision}')"
    val finish = if interrupt == "before" then "" else "COMMIT"
    sql(s"BEGIN; INSERT INTO ledger VALUES $values ON CONFLICT (event_id) DO NOTHING; $finish")
    // Without COMMIT the writer connection has closed with an open transaction.
    if interrupt != "none" then Runtime.getRuntime.halt(75)
    decide(expected, observe(), 0)
  else initial

  result match
    case Action.Acknowledge => println(s"ACK ${expected.eventId}")
    case _ => println(s"STOP ${expected.eventId}")
