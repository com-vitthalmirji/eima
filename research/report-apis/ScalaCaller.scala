package demo

import report.Payout

object ScalaCaller:
  def main(args: Array[String]): Unit =
    require(Payout.sum(Array(1200L, -200L)) == 1000L)
    try
      Payout.sum(Array(Long.MaxValue, 1L, -1L))
      sys.error("Expected overflow")
    catch case _: ArithmeticException => ()
    require(Payout.sum(Array(1200L, -200L)) == 1000L)
