package it.mycinema.app

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONObject

@Composable
private fun Tasto(icona: Int, nome: String, lato: Int = 60, pieno: Boolean = false, premi: () -> Unit) =
    Box(Modifier.size(lato.dp).clip(CircleShape).background(if (pieno) Color.White else Colori.vetro).clickable(role = Role.Button, onClick = premi).semantics { contentDescription = nome }, Alignment.Center) {
        Icon(painterResource(icona), null, Modifier.size((lato * .42f).dp), tint = if (pieno) Color.Black else Color.White)
    }

/** Il telefono come telecomando di ciò che è acceso in casa. [comanda]: dispositivo, comando e il resto dell'ordine. */
@Composable
fun SchermataTelecomando(o: JSONObject, indietro: () -> Unit, comanda: (String, String, JSONObject) -> Unit) = PaginaElenco(stringResource(R.string.remote), indietro) {
    val voci = o.oggetti("voci")
    if (voci.isEmpty()) { vuoto(R.string.remote_none); return@PaginaElenco }
    item {
        var scelto by rememberSaveable { mutableStateOf("") }
        // Senza una scelta: chi sta guardando, poi la TV.
        val d = voci.firstOrNull { it.testo("sessione") == scelto } ?: voci.firstOrNull { it.has("video") } ?: voci.firstOrNull { it.optBoolean("tasti") } ?: voci[0]
        val sessione = d.testo("sessione")
        val ordina = { comando: String, corpo: JSONObject -> comanda(sessione, comando, corpo) }
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp), Arrangement.spacedBy(22.dp), Alignment.CenterHorizontally) {
            Riga(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) { voci.forEach { v -> Pastiglia(v.testo("nome"), v === d) { scelto = v.testo("sessione") } } }
            val v = d.optJSONObject("video")
            if (v == null) Text(stringResource(R.string.remote_nothing), color = Colori.debole, fontSize = 15.sp)
            else {
                Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
                    Box(Modifier.width(64.dp).aspectRatio(2 / 3f).clip(RoundedCornerShape(8.dp))) { Copertina(v.testoONull("poster"), v.testo("titolo"), Modifier.fillMaxWidth().aspectRatio(2 / 3f), conTitolo = false) }
                    Column(Modifier.weight(1f), Arrangement.spacedBy(8.dp)) {
                        Text(v.testo("titolo"), Modifier.semantics { heading() }, color = Colori.testo, fontSize = 18.sp, fontWeight = FontWeight.Bold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        val pos = v.optDouble("pos", 0.0); val durata = v.optDouble("durata", 0.0)
                        if (durata > 0) { Barra((pos * 100 / durata).toInt()); Text(orologio(pos.toInt()) + " / " + orologio(durata.toInt()), color = Colori.debole, fontSize = 13.sp) }
                    }
                }
                val salto = o.intero("salto_s") ?: 10
                Row(horizontalArrangement = Arrangement.spacedBy(18.dp), verticalAlignment = Alignment.CenterVertically) {
                    Tasto(R.drawable.ic_meno10, stringResource(R.string.back_n, salto)) { ordina("salta", JSONObject().put("di", -salto)) }
                    val pausa = v.optBoolean("pausa")
                    Tasto(if (pausa) R.drawable.ic_play else R.drawable.ic_pausa, stringResource(if (pausa) R.string.play else R.string.pause), 84, pieno = true) { ordina(if (pausa) "riprendi" else "pausa", JSONObject()) }
                    Tasto(R.drawable.ic_piu10, stringResource(R.string.forward_n, salto)) { ordina("salta", JSONObject().put("di", salto)) }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (v.optBoolean("prima")) Tasto(R.drawable.ic_indietro, stringResource(R.string.previous_episode), 52) { ordina("prima", JSONObject()) }
                    Tasto(R.drawable.ic_chiudi, stringResource(R.string.stop_video), 52) { ordina("ferma", JSONObject()) }
                    if (v.optBoolean("dopo")) Tasto(R.drawable.ic_prossimo, stringResource(R.string.next_episode), 52) { ordina("dopo", JSONObject()) }
                }
            }
            if (d.optBoolean("volume")) Row(horizontalArrangement = Arrangement.spacedBy(18.dp), verticalAlignment = Alignment.CenterVertically) {
                Tasto(R.drawable.ic_giu, stringResource(R.string.volume_down), 52) { ordina("volume", JSONObject().put("di", -1)) }
                Icon(painterResource(R.drawable.ic_volume), null, Modifier.size(24.dp), tint = Colori.tenue)
                Tasto(R.drawable.ic_su, stringResource(R.string.volume_up), 52) { ordina("volume", JSONObject().put("di", 1)) }
            }
            if (d.optBoolean("tasti")) {
                val tasto = { t: String -> ordina("tasto", JSONObject().put("tasto", t)) }
                Column(Modifier.clip(RoundedCornerShape(32.dp)).background(Colori.pannello).padding(18.dp), Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
                    Tasto(R.drawable.ic_su, stringResource(R.string.key_up), 68) { tasto("su") }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Tasto(R.drawable.ic_sinistra, stringResource(R.string.key_left), 68) { tasto("sinistra") }
                        Box(Modifier.size(80.dp).clip(CircleShape).background(Color.White).clickable(role = Role.Button) { tasto("ok") }, Alignment.Center) { Text("OK", color = Color.Black, fontSize = 18.sp, fontWeight = FontWeight.Bold) }
                        Tasto(R.drawable.ic_destra, stringResource(R.string.key_right), 68) { tasto("destra") }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Tasto(R.drawable.ic_indietro, stringResource(R.string.back), 56) { tasto("indietro") }
                        Tasto(R.drawable.ic_giu, stringResource(R.string.key_down), 68) { tasto("giu") }
                        Spacer(Modifier.size(56.dp))
                    }
                }
                var testo by rememberSaveable { mutableStateOf("") }
                val manda = { if (testo.isNotBlank()) { ordina("testo", JSONObject().put("testo", testo.trim())); testo = "" } }
                Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
                    OutlinedTextField(testo, { testo = it }, Modifier.weight(1f), label = { Text(stringResource(R.string.search_on_tv)) }, singleLine = true, keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search), keyboardActions = KeyboardActions { manda() })
                    Pulsante(stringResource(R.string.send), premi = manda)
                }
            }
        }
    }
}

/** Le trame degli episodi già visti, una stagione sotto l'altra: l'ultima per prima. */
@Composable
fun SchermataStoria(o: JSONObject, indietro: () -> Unit) = PaginaElenco(stringResource(R.string.story), indietro) {
    val fino = o.optJSONObject("fino")
    val stagioni = o.oggetti("stagioni")
    if (fino == null || stagioni.isEmpty()) { vuoto(R.string.story_none); return@PaginaElenco }
    item { Text(o.testo("titolo") + "\n" + stringResource(R.string.story_until, sigla(fino.intero("st") ?: 0, fino.intero("ep") ?: 0)), Modifier.padding(horizontal = 16.dp), color = Colori.tenue, fontSize = 15.sp, lineHeight = 21.sp) }
    stagioni.reversed().forEach { st ->
        item { Text(stringResource(R.string.season, st.intero("n") ?: 0), Modifier.padding(start = 16.dp, end = 16.dp, top = 22.dp, bottom = 6.dp).semantics { heading() }, color = Colori.testo, fontSize = 18.sp, fontWeight = FontWeight.Bold) }
        st.oggetti("episodi").forEach { e ->
            item { Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp), Arrangement.spacedBy(3.dp)) {
                Text("${e.intero("n")}. ${e.testo("titolo")}", color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                Text(e.testo("trama"), color = Colori.tenue, fontSize = 15.sp, lineHeight = 21.sp)
            } }
        }
    }
}
