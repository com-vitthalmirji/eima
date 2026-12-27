import java.nio.file.{Files, Paths}
import org.apache.parquet.example.data.Group
import org.apache.parquet.hadoop.ParquetReader
import org.apache.parquet.hadoop.example.GroupReadSupport
import org.apache.hadoop.fs.Path
import scala.util.Using

object Host {
  private def local(format: String): String = {
    val counts = Array.fill(4)(0L)
    val totals = Array.fill(4)(0L)
    def accept(group: Int, cents: Long): Unit = {
      counts(group) += 1
      totals(group) = Math.addExact(totals(group), cents)
    }
    if (format == "csv") {
      // The generated file has only unquoted integer fields.
      Using.resource(scala.io.Source.fromFile("events.csv")) { src =>
        src.getLines().foreach { line =>
          val fields = line.split(',')
          require(fields.length == 4)
          if (fields(3) == "1") accept(fields(1).toInt, fields(2).toLong)
        }
      }
    } else {
      val reader = ParquetReader.builder[Group](new GroupReadSupport, new Path("events.parquet")).build()
      Using.resource(reader) { in =>
        Iterator.continually(in.read()).takeWhile(_ != null).foreach { row =>
          if (row.getLong(3, 0) == 1) accept(row.getLong(1, 0).toInt, row.getLong(2, 0))
        }
      }
    }
    (0 until 4).map(g => s"$g,${counts(g)},${totals(g)}\n").mkString
  }

  def main(args: Array[String]): Unit = {
    val Array(engine, format, stage) = args
    val expected = Files.readString(Paths.get(stage + ".expected"))
    for (i <- 0 until 7) {
      val start = System.nanoTime()
      val text = if (engine == "scala") local(format) else {
        val cmd = if (engine == "rust") Seq("./rust", format, stage) else Seq("./bstage", format)
        val proc = new ProcessBuilder(cmd: _*).redirectError(ProcessBuilder.Redirect.INHERIT).start()
        val bytes = Using.resource(proc.getInputStream)(_.readAllBytes())
        require(proc.waitFor() == 0)
        new String(bytes, "UTF-8")
      }
      val elapsed = System.nanoTime() - start
      require(text == expected, text)
      if (i == 0) Files.writeString(Paths.get(s"$engine-$format-$stage.result"), text)
      println(s"RUN $engine-$format-$stage $i $elapsed")
    }
  }
}
