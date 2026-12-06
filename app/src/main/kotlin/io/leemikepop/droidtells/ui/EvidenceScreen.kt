package io.leemikepop.droidtells.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.unit.dp
import io.leemikepop.droidtells.report.Signal

private const val HEADER = "Raw evidence — scored on the host by droidtells-score"

/** The evidence as list items: a header, then per axis one expandable card per family. Colour is by row status only. */
fun LazyListScope.evidenceItems(groups: List<AxisEvidence>) {
    item(key = "evidence:header") {
        Text(HEADER, style = MaterialTheme.typography.titleSmall)
    }
    for (group in groups) {
        item(key = "axis:${group.axis}") {
            Text(group.axis, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp))
            HorizontalDivider()
        }
        items(group.families.size, key = { "family:${group.axis}:${group.families[it].id}" }) { index ->
            FamilyCard(group.families[index])
        }
    }
}

private fun summary(f: FamilyEvidence): String = buildList {
    add("${f.present} present")
    add("${f.absent} absent")
    if (f.error > 0) add("${f.error} error")
    if (f.missing > 0) add("${f.missing} missing")
}.joinToString(" · ")

@Composable
private fun FamilyCard(family: FamilyEvidence) {
    var expanded by rememberSaveable(family.id) { mutableStateOf(false) }
    Card(modifier = Modifier.fillMaxWidth().clickable { expanded = !expanded }) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(family.title, style = MaterialTheme.typography.titleSmall)
            Text(summary(family), style = MaterialTheme.typography.bodySmall)
            if (expanded) {
                HorizontalDivider()
                family.rows.forEach { EvidenceRowView(it) }
            }
        }
    }
}

@Composable
private fun EvidenceRowView(row: EvidenceRow) {
    val muted = MaterialTheme.colorScheme.onSurfaceVariant
    val color: Color = when (row.status) {
        Signal.ERROR -> MaterialTheme.colorScheme.error
        Signal.ABSENT, MISSING -> muted
        else -> MaterialTheme.colorScheme.onSurface
    }
    val style = if (row.status == MISSING) FontStyle.Italic else FontStyle.Normal
    Column {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(row.key, color = color, fontStyle = style, style = MaterialTheme.typography.labelMedium, modifier = Modifier.weight(1f))
            Text(row.status, color = color, fontStyle = style, style = MaterialTheme.typography.labelSmall)
        }
        row.value?.let {
            Text(it, color = color, style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace)
        }
    }
}
