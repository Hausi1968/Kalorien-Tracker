package de.kh.kalorientracker.data

import android.content.Context
import androidx.room.withTransaction
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.zip.GZIPInputStream

/**
 * Bundeslebensmittelschlüssel (BLS 4.0, Max Rubner-Institut, Lizenz CC BY 4.0): rund 7.100 Lebensmittel und
 * Gerichte mit geprüften Durchschnittswerten. Datei assets/bls.tsv.gzip, gebaut mit werkzeuge/bls/baue_bls.py.
 *
 * Ersetzt die gerundeten Startdaten: Tagebuch, Favoriten und Rezepte, die auf ein Startlebensmittel zeigen,
 * zeigen danach auf den passenden BLS-Eintrag (die Werte alter Tagebuch-Einträge bleiben, wie sie sind).
 */
class BlsImport(private val context: Context, private val db: AppDatabase) {
    private val prefs = context.getSharedPreferences("katalog", Context.MODE_PRIVATE)

    suspend fun fallsNoetig() = withContext(Dispatchers.IO) {
        if (prefs.getInt("bls", 0) >= VERSION) return@withContext
        val datei = runCatching { context.assets.open(DATEI) }.getOrNull() ?: return@withContext
        GZIPInputStream(datei).bufferedReader().useLines { zeilen ->
            zeilen.drop(1).mapNotNull(::zeile).chunked(1000).forEach { stapel ->
                db.withTransaction {
                    db.food().fuegeEin(stapel.map { it.food })
                    // Bei einer neuen BLS-Version Portionen neu setzen (Richtwerte kommen beim Öffnen wieder dazu)
                    db.food().loescheServings(stapel.map { it.food.id })
                    db.food().fuegeServingsEin(stapel.flatMap { it.portionen })
                    stapel.forEach { z -> z.ersetzt.forEach { alt -> haengeUm(alt, z.food.id) } }
                }
            }
        }
        // Übrige Startdaten ohne Bezug braucht niemand mehr, sonst stünde "Apfel" doppelt in der Suche
        db.withTransaction {
            db.openHelper.writableDatabase.execSQL(
                """
                DELETE FROM food WHERE source = 'start'
                  AND id NOT IN (SELECT foodRef FROM diary_entry WHERE foodRef IS NOT NULL)
                  AND id NOT IN (SELECT foodId FROM favorite)
                  AND id NOT IN (SELECT foodId FROM recipe_ingredient)
                """.trimIndent(),
            )
        }
        prefs.edit().putInt("bls", VERSION).apply()
    }

    private fun haengeUm(alt: String, neu: String) {
        val s = db.openHelper.writableDatabase
        s.execSQL("UPDATE diary_entry SET foodRef = ? WHERE foodRef = ?", arrayOf(neu, alt))
        s.execSQL("UPDATE OR IGNORE favorite SET foodId = ? WHERE foodId = ?", arrayOf(neu, alt))
        s.execSQL("DELETE FROM favorite WHERE foodId = ?", arrayOf(alt))
        s.execSQL("UPDATE recipe_ingredient SET foodId = ? WHERE foodId = ?", arrayOf(neu, alt))
        s.execSQL("DELETE FROM food WHERE id = ? AND source = 'start'", arrayOf(alt))
    }

    private class Zeile(val food: FoodEntity, val portionen: List<ServingEntity>, val ersetzt: List<String>)

    private fun zeile(z: String): Zeile? {
        val f = z.split('\t')
        if (f.size < 16) return null
        fun d(i: Int) = f[i].takeIf { it.isNotEmpty() }?.toDoubleOrNull()
        val id = "bls:${f[0]}"
        val name = f[1].ifEmpty { return null }
        val einheit = if (f[3] == "ml") "ml" else "g"
        val norm = de.kh.kalorientracker.core.SuchText.normalisiere(name)
        val food = FoodEntity(
            id = id, source = "bls", barcode = null, name = name,
            nameNorm = if (f[2].isBlank()) norm else "$norm ${f[2]}", brand = null, unitBase = einheit,
            kcal = d(4) ?: return null, fett = d(5), gesFett = d(6), kh = d(7), zucker = d(8), ballaststoffe = d(9),
            eiweiss = d(10), salz = d(11), beliebtheit = f[12].toIntOrNull() ?: 0, mikros = f[14].ifEmpty { null },
        )
        val weitere = f[13].split('|').filter { it.isNotBlank() }.mapNotNull { p ->
            val t = p.split('=')
            if (t.size < 3) return@mapNotNull null
            ServingEntity(foodId = id, label = t[0], gramm = t[1].toDoubleOrNull() ?: return@mapNotNull null, isDefault = t[2] == "1")
        }
        val portionen = listOf(ServingEntity(foodId = id, label = "100 $einheit", gramm = 100.0, isDefault = weitere.none { it.isDefault })) + weitere
        return Zeile(food, portionen, f[15].split(',').filter { it.isNotBlank() })
    }

    companion object {
        /** Bei einer neuen BLS-Datei hochzählen, dann liest die App sie beim nächsten Start ein. */
        const val VERSION = 1
        const val DATEI = "bls.tsv.gzip"
    }
}
