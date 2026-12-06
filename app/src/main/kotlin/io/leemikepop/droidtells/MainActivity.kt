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
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import io.leemikepop.droidtells.collect.Collector
import io.leemikepop.droidtells.report.Report
import io.leemikepop.droidtells.ui.FamilyIndex
import io.leemikepop.droidtells.ui.evidenceItems
import io.leemikepop.droidtells.ui.fallbackEvidence
import io.leemikepop.droidtells.ui.groupEvidence
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import kotlin.concurrent.thread
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * One screen: a Scan button and the collected signals grouped by the scorer's families. No verdicts; scoring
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

@Composable
private fun ScanScreen(scan: () -> Report) {
    val context = LocalContext.current
    // A missing or corrupt asset must not crash the app: fall back to one flat group (null until read).
    val familiesResult by produceState<Result<FamilyIndex>?>(null, context) {
        value = withContext(Dispatchers.IO) {
            runCatching { FamilyIndex.parse(context.assets.open("families.json").bufferedReader().use { it.readText() }) }
        }
    }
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
            val result = familiesResult
            val index = result?.getOrNull()
            if (result == null) {
                item { Text("loading families…", style = MaterialTheme.typography.bodySmall) }
            } else if (index == null) {
                item { Text("families.json unavailable", style = MaterialTheme.typography.bodySmall) }
            }
            evidenceItems(if (index != null) groupEvidence(current, index) else fallbackEvidence(current))
        }
    }
}
