package playground.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.navigation.NavController as ImportedController
import fixture.contracts.Controller
import kotlinx.coroutines.DelicateCoroutinesApi
import kotlinx.coroutines.GlobalScope
import kotlinx.coroutines.launch

// Форматирование: сравните пробелы и переносы до и после Reformat.
fun label(id:Int):String{
    // TODO: replace the sample label
    return render(
        "Demo",
        id
    )
}

private fun render(name: String, id: Int) = "$name #$id"

// F04: после форматирования короткий вызов label(7) остаётся в строку,
// а три аргумента listOf располагаются по одному на строке.
fun demoTickets() = listOf(label(7), label(8), label(9))

// Стандартный ktlint: отступы, операторы, запятые, шаблон строки.
fun receipt(name:String,count:Int):String{
  val total=count*2;
  val lines=listOf(name,"${name}")


  return if(total>0) lines.joinToString() else "empty"
}

// Наши правила: конструктор, Modifier, if, intent и ветки when.
class Ticket(val city: String, val street: String, val house: Int, val flat: Int)

fun cardModifier() = Modifier.pad().border()

fun isAvailable(online: Boolean, ready: Boolean): Boolean {
    if (
        online &&
        ready
    ) {
        return true
    }
    return false
}

private fun intent(action: () -> Unit) = action()

fun refresh() = intent {
    println("refresh")
}

fun status(code: Int): String = when (code) {
    0 -> "new"

    1 -> {
        println("pending")
        "pending"
    }
    else -> "closed"
}

fun tags(
    first: String,
    second: String,
) = listOf(
    first,
    second,
)

// Допустимый пример: компактная запись вокруг вложенной лямбды сохраняется.
fun nested() = println(run {
    val number = 2
    number * number
})

// Detekt: эти замечания форматтер не исправляет.
@Preview
@Composable
fun TicketPreview() = Unit

fun pendingTitle(): String = TODO("Choose a title")

@OptIn(DelicateCoroutinesApi::class)
fun unownedJob() = GlobalScope.launch { println("sample") }

// Архитектура: четыре способа передать запрещённый тип в экран.
@Composable fun DirectScreen(controller: androidx.navigation.NavController) {}
@Composable fun AliasScreen(controller: Controller) {}
@Composable fun SubtypeScreen(controller: androidx.navigation.NavHostController) {}
@Composable fun GenericScreen(controller: List<ImportedController?>) {}

// Для сравнения: эти три функции проходят проверку экранов.
@Composable fun CallbackScreen(onBack: () -> Unit) {}
@Composable fun AppNavHost(controller: androidx.navigation.NavController) {}
fun PlainScreen(controller: androidx.navigation.NavController) {}

// Слой UI: даже неявный тип результата может оказаться сетевой моделью.
fun card() = fixture.contracts.loadCard()

// Допустимый вариант: возвращаем собственную модель.
data class Value(val id: String)
fun value(): Value = Value("synthetic")
