import java.nio.file.Path

object DailyOrders:
  case class Order(order_id: String, bill_to: String, ship_to: String)
  val contract = Columns.of[Order](Reader.Position)

  def main(args: Array[String]): Unit = args.toList match
    case Nil => println(contract.arguments.mkString(" "))
    case List(worker, input) => sys.exit(contract.check(Path.of(worker), Path.of(input)))
    case _ => sys.error("Expected no arguments or a worker and an input path")
