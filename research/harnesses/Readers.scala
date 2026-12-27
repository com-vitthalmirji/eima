object Readers:
  // One fixed day, client, profile group and sample. IDs are unique in this scope.
  case class Event(id: String, exit: String, products: List[String])
  case class Counts(byProduct: Map[String, Int], unique: Int)

  // Both readers count only events represented after expanding the product list.
  def bounces(e: Event): Boolean = e.exit == "bounce" && e.products.nonEmpty

  def memberships(events: Iterator[Event]): Set[(String, String)] =
    events.filter(bounces).flatMap(e => e.products.map(_ -> e.id)).toSet

  def perProduct(pairs: Set[(String, String)]): Map[String, Int] =
    pairs.groupMapReduce(_._1)(_ => 1)(_ + _)

  def unique(events: Iterator[Event]): Int =
    events.filter(bounces).map(_.id).toSet.size

  def together(events: Iterator[Event]): Counts =
    val pairs = memberships(events)
    Counts(perProduct(pairs), pairs.map(_._2).size)

  // A reader handed only product totals has no event identity to inspect.
  val invalidRead = scala.compiletime.testing.typeCheckErrors(
    """Readers.unique(Map("a" -> 1, "b" -> 1))"""
  )

@main def checkReaders(): Unit =
  import Readers.*
  val shared = Event("1", "bounce", List("a", "a", "b"))
  val others = List(Event("2", "disable", List("a")), Event("3", "abandonment", List("a")))
  val split = List(Event("1", "bounce", List("a")), Event("4", "bounce", List("b")))
  val products = Map("a" -> 1, "b" -> 1)
  val cases = List(
    (shared :: others, Counts(products, 1)),
    (split ++ others, Counts(products, 2)),
    (List(shared, shared), Counts(products, 1)),
    (List(Event("5", "bounce", Nil)), Counts(Map.empty, 0)),
    (others, Counts(Map.empty, 0)),
    (List.empty[Event], Counts(Map.empty, 0))
  )
  for (input, expected) <- cases do
    var visits = 0
    def read() = input.iterator.map { event => visits += 1; event }
    assert(Counts(perProduct(memberships(read())), unique(read())) == expected)
    assert(visits == 2 * input.size)
    visits = 0
    assert(together(read()) == expected)
    assert(visits == input.size)
  assert(invalidRead.exists(_.message.contains("Iterator")))
  println("Two readers: 6 fixtures passed, 6 vs 3 event visits on the first, grouped input rejected")
