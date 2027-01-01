package de.kh.kalorientracker.core

import java.text.Normalizer

/** Normalisiert Text für die Volltextsuche: klein, Umlaute ausgeschrieben, Sonderzeichen weg. */
object SuchText {
    fun normalisiere(s: String): String {
        val lower = s.lowercase()
            .replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
        val ohneAkzente = Normalizer.normalize(lower, Normalizer.Form.NFD).replace(Regex("\\p{M}+"), "")
        return ohneAkzente.replace(Regex("[^a-z0-9 ]"), " ").replace(Regex("\\s+"), " ").trim()
    }

    /**
     * Grundform eines Suchworts, damit die Mehrzahl auch die Einzahl findet ("erdbeeren" findet "Erdbeere roh").
     * Bewusst grob: Die Suche sucht ohnehin nach Wortanfängen, eine kürzere Form findet also nur mehr, nie weniger.
     */
    fun grundform(wort: String): String = when {
        wort == "aepfel" -> "apfel"
        wort == "eier" -> "ei"
        wort.endsWith("nuesse") -> wort.dropLast(6) + "nuss"
        wort.length > 4 && (wort.endsWith("n") || wort.endsWith("s")) -> wort.dropLast(1)
        else -> wort
    }

    /** Baut eine FTS-MATCH-Abfrage mit Präfixsuche je Wort: "reis gek" -> "reis* gek*". Leer, wenn zu kurz. */
    fun ftsAbfrage(eingabe: String): String {
        val woerter = normalisiere(eingabe).split(' ').filter { it.length >= 2 }
        return woerter.joinToString(" ") { "$it*" }
    }
}

/** Ranking der Treffer: zuletzt gegessen > Favorit > Name beginnt mit Suchwort > erstes Wort passt genau > Grundnahrungsmittel > Beliebtheit. */
object Ranking {
    data class Kandidat(
        val id: String,
        val name: String,
        val istGrundnahrungsmittel: Boolean,
        val beliebtheit: Int,
        val zuletztGegessenVorTagen: Int?,
        val istFavorit: Boolean,
    )

    fun sortiere(eingabe: String, kandidaten: List<Kandidat>): List<Kandidat> {
        val eingegeben = SuchText.normalisiere(eingabe).substringBefore(' ')
        val erstesWort = SuchText.grundform(eingegeben)
        return kandidaten.sortedWith(
            compareByDescending<Kandidat> { k -> k.zuletztGegessenVorTagen?.let { 1000 - it.coerceAtMost(999) } ?: 0 }
                .thenByDescending { it.istFavorit }
                .thenByDescending { SuchText.normalisiere(it.name).startsWith(erstesWort) }
                // "apfel" zeigt "Apfel roh" vor "Apfelwein": erstes Wort des Namens passt genau
                .thenByDescending { SuchText.normalisiere(it.name).substringBefore(' ').let { w -> w == eingegeben || w == erstesWort } }
                .thenByDescending { it.istGrundnahrungsmittel }
                .thenByDescending { it.beliebtheit }
                .thenBy { it.name.length },
        )
    }
}
