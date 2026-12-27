import java.nio.file.{Files, Paths}
import java.lang.management.ManagementFactory
import org.apache.spark.sql.SparkSession

object SparkRun {
  def main(args: Array[String]): Unit = {
    val mode = args.head
    val b = SparkSession.builder().master("local[4]").appName("Payout")
      .config("spark.ui.enabled", "false")
      .config("spark.sql.adaptive.enabled", "false")
      .config("spark.sql.shuffle.partitions", "4")
      .config("spark.sql.files.maxPartitionBytes", "4194304")
      .config("spark.memory.offHeap.enabled", "true")
      .config("spark.memory.offHeap.size", "1g")
    if (mode == "comet") {
      b.config("spark.plugins", "org.apache.spark.CometPlugin")
       .config("spark.shuffle.manager", "org.apache.spark.sql.comet.execution.shuffle.CometShuffleManager")
       .config("spark.comet.explain.fallback.enabled", "true")
    }
    val spark = b.getOrCreate()
    try {
      val cpu = ManagementFactory.getOperatingSystemMXBean.asInstanceOf[com.sun.management.OperatingSystemMXBean]
      spark.udf.register("checkedFlag", (n: Long) => n == 1L)
      spark.read.parquet("fees.parquet").createOrReplaceTempView("fees")
      for (format <- Seq("parquet", "csv")) {
        val schema = "event LONG, payout LONG, cents LONG, eligible LONG"
        val data = if (format == "csv") spark.read.schema(schema).option("mode", "FAILFAST").csv("events.csv")
                   else spark.read.parquet("events.parquet")
        data.createOrReplaceTempView("events")
        for (stage <- Seq("core", "joined", "udf", "guard", "counted")) {
          val name = s"$mode-$format-$stage"
          val base = if (stage == "core") "core" else "joined"
          val query = Files.readString(Paths.get(base + ".sql"))
          val sql = stage match {
            case "udf" => query.replace("eligible = 1", "checkedFlag(eligible)")
            case "guard" => query.replace("eligible = 1",
              "eligible = 1 AND assert_true(cents BETWEEN -10100 AND 10100) IS NULL")
            case "counted" => query.replace("AS total",
              "AS total, sum(CASE WHEN cents BETWEEN -10100 AND 10100 THEN 0 ELSE 1 END) AS errors")
            case _ => query
          }
          val expected = Files.readString(Paths.get(base + ".expected"))
          for (i <- 0 until 7) {
            val df = spark.sql(sql)
            val cpuStart = cpu.getProcessCpuTime()
            val start = System.nanoTime()
            val rows = df.collect()
            val elapsed = System.nanoTime() - start
            val used = cpu.getProcessCpuTime() - cpuStart
            if (stage == "counted") require(rows.forall(_.getLong(3) == 0L), "invalid amount")
            val result = rows.map(_.toSeq.take(3).mkString(",")).sorted.mkString("", "\n", "\n")
            require(result == expected, s"$name failed: $result")
            if (i == 0) {
              val plan = df.queryExecution.executedPlan.toString
              Files.writeString(Paths.get(name + ".plan"), plan)
              if (mode == "spark") require(!plan.contains("Comet"), plan)
              if (mode == "comet" && format == "parquet" && stage == "core")
                require(plan.contains("CometNativeScan") && plan.contains("CometHashAggregate"), plan)
              Files.writeString(Paths.get(name + ".result"), result)
            }
            println(s"RUN $name $i $elapsed $used")
          }
          if (format == "parquet" && (stage == "counted" || stage == "guard")) {
            spark.read.parquet("bad.parquet").createOrReplaceTempView("bad")
            val invalid = spark.sql(sql.replace("FROM events ", "FROM bad "))
            if (stage == "counted") {
              val rows = invalid.collect()
              require(rows.length == 1 && rows.head.getLong(3) == 1L)
            } else {
              val failure = scala.util.Try(invalid.collect()).failed.get
              require(failure.toString.contains("USER_RAISED_EXCEPTION"), failure.toString)
            }
            println(s"REJECT $name")
          }
        }
      }
    } finally spark.stop()
  }
}
