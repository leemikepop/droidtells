package io.leemikepop.droidtells

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import io.leemikepop.droidtells.collect.Collector
import io.leemikepop.droidtells.report.Report
import io.leemikepop.droidtells.report.Signal
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import kotlin.concurrent.thread
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * One screen: a Scan button and the collected signals grouped by key prefix. No verdicts; scoring
 * happens on the host.
 *
 * Headless mode (`am start -W -n <appId>/.MainActivity --ez headless true`) collects once, writes
 * `files/reports/latest.json`, logs [DONE_MARKER] and finishes.
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (intent.getBooleanExtra(EXTRA_HEADLESS, false)) {
            setContent { MaterialTheme { Scaffold { padding -> Text("Exporting report…", Modifier.padding(padding).padding(16.dp)) } } }
            if (savedInstanceState == null) exportHeadless()
            return
        }
        setContent { MaterialTheme { ScanScreen(scan = { Collector.run(applicationContext) }) } }
    }

    private fun exportHeadless() {
        thread(name = "droidtells-export") {
            try {
                val file = writeReport(Collector.run(applicationContext))
                Log.i(TAG, "$DONE_MARKER ${file.absolutePath}")
            } catch (e: Exception) {
                Log.e(TAG, "$FAILED_MARKER ${e.javaClass.simpleName}: ${e.message}", e)
            }
            runOnUiThread { finish() }
        }
    }

    /** Writes `latest.json.tmp`, then renames it over `latest.json`, so readers never see a partial file. */
    private fun writeReport(report: Report): File {
        val dir = File(filesDir, "reports").apply { mkdirs() }
        val tmp = File(dir, "latest.json.tmp")
        val target = File(dir, "latest.json")
        tmp.writeText(report.toJson() + "\n")
        Files.move(tmp.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
        return target
    }

    companion object {
        const val TAG = "droidtells"
        const val EXTRA_HEADLESS = "headless"
        const val DONE_MARKER = "DROIDTELLS_REPORT_DONE"
        const val FAILED_MARKER = "DROIDTELLS_REPORT_FAILED"
    }
}

private val GROUPS = listOf("build.", "prop.", "native.")

@Composable
private fun ScanScreen(scan: () -> Report) {
    var report by remember { mutableStateOf<Report?>(null) }
    var scanning by remember { mutableStateOf(false) }
    var failure by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    Scaffold { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Button(
                    onClick = {
                        scanning = true
                        failure = null
                        scope.launch {
                            // Collection loads the native library and can take seconds under the
                            // native bridge, so keep it off the main thread.
                            try {
                                report = withContext(Dispatchers.Default) { scan() }
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Throwable) {
                                failure = "${e.javaClass.simpleName}: ${e.message}"
                            } finally {
                                scanning = false
                            }
                        }
                    },
                    enabled = !scanning,
                    modifier = Modifier.fillMaxWidth(),
                ) { Text(if (scanning) "Scanning…" else "Scan") }
            }
            failure?.let { message ->
                item {
                    Text(
                        "Scan failed: $message",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
            }
            val current = report ?: return@LazyColumn
            item {
                Text(
                    "${current.app.packageName} (${current.app.flavor}) · ${current.collectedAt} · ${current.collectionMs} ms",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            val keys = current.signals.keys.sorted()
            val groups = GROUPS.map { prefix -> prefix to keys.filter { it.startsWith(prefix) } } +
                ("other" to keys.filter { key -> GROUPS.none { key.startsWith(it) } })
            for ((prefix, groupKeys) in groups) {
                if (groupKeys.isEmpty()) continue
                item(key = "header:$prefix") {
                    Text(prefix.removeSuffix("."), style = MaterialTheme.typography.titleMedium)
                    HorizontalDivider()
                }
                items(groupKeys, key = { it }) { key -> SignalRow(key, current.signals.getValue(key)) }
            }
        }
    }
}

@Composable
private fun SignalRow(key: String, signal: Signal) {
    val detail = when (signal.status) {
        Signal.PRESENT -> signal.value.toString()
        Signal.ERROR -> signal.error.orEmpty()
        else -> ""
    }
    Column {
        Text("$key  [${signal.status}]", style = MaterialTheme.typography.labelMedium)
        if (detail.isNotEmpty()) {
            Text(detail, style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace)
        }
    }
}
