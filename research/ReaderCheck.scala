import org.apache.spark.sql.SparkSession
import scala.util.Try

object ReaderCheck {
  def main(args: Array[String]): Unit = {
    val spark = SparkSession.builder().master("local[1]").appName("orders")
      .config("spark.ui.enabled", "false").getOrCreate()
    try {
      def read(path: String, enforce: Boolean) = spark.read
        .schema("order_id STRING, bill_to STRING, ship_to STRING")
        .option("header", true).option("enforceSchema", enforce).csv(path)
        .select("bill_to", "ship_to").collect().head
      val good = read(args(0), false)
      val swapped = read(args(1), true)
      val named = spark.read.option("header", true).csv(args(1))
        .select("bill_to", "ship_to").collect().head
      require(named == good)
      val failure = Try(read(args(1), false)).failed.get
      val causes = Iterator.iterate(failure)(_.getCause).takeWhile(_ != null)
      require(causes.exists(_.toString.contains("CSV header does not conform")))
      println(s"original=$good swapped=$swapped named=$named strict=refused")
      require(good.toSeq == Seq("Berlin", "Hamburg"))
      require(swapped.toSeq == Seq("Hamburg", "Berlin"))
    } finally spark.stop()
  }
}
