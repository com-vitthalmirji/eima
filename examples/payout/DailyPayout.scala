import java.nio.file.Path

object DailyPayout:
  val report = Payout(
    id = "po_17", currency = "EUR",
    items = Path.of("sample/items.csv"),
    approved = Path.of("sample/approved.csv"),
    deposit = Path.of("sample/deposit.csv")
  )

  def main(args: Array[String]): Unit = args.toList match
    case Nil => println(report.explain)
    case List(worker) => sys.exit(report.run(Path.of(worker)))
    case _ => sys.error("Expected no arguments or a worker path")
