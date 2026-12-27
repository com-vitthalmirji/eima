import scala.compiletime.constValueTuple
import scala.deriving.Mirror
import java.nio.file.Path

enum Reader:
  case Position, Name

final case class Columns(names: List[String], reader: Reader):
  require(names.nonEmpty && names.distinct == names && names.forall(_.matches("[A-Za-z0-9_]+")),
    "Expected distinct unquoted column names")

  def arguments: List[String] =
    List(reader.toString.toLowerCase(java.util.Locale.ROOT), names.mkString(","))

  def check(worker: Path, input: Path): Int =
    val command = worker.toAbsolutePath.toString :: (arguments :+ input.toAbsolutePath.toString)
    new ProcessBuilder(command*).inheritIO().start().waitFor()

object Columns:
  inline def of[A](reader: Reader)(using model: Mirror.ProductOf[A]): Columns =
    Columns(constValueTuple[model.MirroredElemLabels].toList.map(_.toString), reader)
