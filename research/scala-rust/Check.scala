import scala.util.Try

final class Ledger:
  @native def sum(values: Array[Long]): Long

@main def check(library: String): Unit =
  System.load(library)
  val ledger = new Ledger
  def verify(values: Array[Long], expected: Either[Class[?], Long]): Unit =
    def outcome(f: => Long) = Try(f).toEither.left.map(_.getClass)
    require(outcome(values.foldLeft(0L)(Math.addExact)) == expected)
    require(outcome(ledger.sum(values)) == expected)

  verify(Array.empty, Right(0L))
  verify(Array(1200, -200), Right(1000L))
  verify(Array(1300, -300), Right(1000L))
  verify(Array(100, -100), Right(0L))
  verify(Array(Long.MaxValue, 1, -1), Left(classOf[ArithmeticException]))
  verify(Array(Long.MinValue, -1), Left(classOf[ArithmeticException]))
  verify(null, Left(classOf[NullPointerException]))
  verify(Array(1, 2), Right(3L))
  verify(Array.fill(65536)(-2L), Right(-131072L))
  println("Scala and Rust matched all nine expectations")

  // Splitting the same input can hide an intermediate overflow.
  val values = Array(Long.MaxValue, 1L, -1L)
  val (first, rest) = values.splitAt(1)
  val combined = Math.addExact(ledger.sum(first), ledger.sum(rest))
  require(combined == Long.MaxValue)
  verify(values, Left(classOf[ArithmeticException]))
  println("Independent sums hid an overflow detected by the ordered fold")
