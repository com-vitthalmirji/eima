import java.nio.file.Path
import scala.util.Using

/** One supported operation. An ordinary Scala closure is never sent to a worker. */
final case class Payout(id: String, currency: String, items: Path, approved: Path, deposit: Path):
  require(id.matches("[A-Za-z0-9_-]{1,128}"), "Invalid payout ID")
  require(currency == "EUR", "review-v1 supports EUR only")

  private val inputs = List(items, approved, deposit).map(_.toAbsolutePath.normalize.toString)
  require(inputs.distinct.size == 3, "Use three distinct input paths")

  def arguments: List[String] = List("review-v1", id, currency) ++ inputs

  def explain: String =
    s"""review-v1 $id $currency
       |Items     ${inputs(0)}
       |Approved  ${inputs(1)}
       |Deposit   ${inputs(2)}
       |Compare unique transaction IDs and exact cents. Hold any difference.
       |Read only. No publication or acknowledgement.""".stripMargin

  def run(worker: Path): Int =
    val command = worker.toAbsolutePath.toString :: arguments
    val process = new ProcessBuilder(command*).redirectError(ProcessBuilder.Redirect.INHERIT).start()
    val text = Using.resource(process.getInputStream)(_.readAllBytes())
    val status = process.waitFor()
    val report = new String(text, java.nio.charset.StandardCharsets.UTF_8)
    status match
      case 0 | 2 =>
        val verdict = if status == 0 then "MATCH" else "HOLD"
        require(report.startsWith(s"$verdict $id $currency cents | ") && report.endsWith("\n"),
          "Worker returned an inconsistent review")
        print(report)
      case _ => require(report.isEmpty, "Unexpected report on failure")
    status
