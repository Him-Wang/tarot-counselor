package com.olivia.tarot;

import android.content.Context;
import android.content.SharedPreferences;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

/** Loads card/spread JSON from assets and manages local memory SQLite. */
public class DataManager {
    private static DataManager sInstance;
    private final Context ctx;
    public final List<Card> deck = new ArrayList<>();
    public final List<Spread> spreads = new ArrayList<>();
    private MemoryDb db;
    private SharedPreferences prefs;

    private DataManager(Context c) {
        ctx = c.getApplicationContext();
        loadJson();
        db = new MemoryDb(ctx);
        prefs = ctx.getSharedPreferences("olivia", Context.MODE_PRIVATE);
    }

    public static synchronized DataManager get(Context c) {
        if (sInstance == null) sInstance = new DataManager(c);
        return sInstance;
    }

    private void loadJson() {
        try {
            InputStream is = ctx.getAssets().open("data.json");
            byte[] buf = new byte[is.available()];
            is.read(buf);
            is.close();
            String json = new String(buf, "UTF-8");
            JSONObject root = new JSONObject(json);
            JSONArray deck = root.getJSONArray("deck");
            for (int i = 0; i < deck.length(); i++)
                this.deck.add(new Card(deck.optJSONObject(i)));
            JSONArray sp = root.getJSONArray("spreads");
            for (int i = 0; i < sp.length(); i++)
                this.spreads.add(new Spread(sp.optJSONObject(i)));
        } catch (Exception e) {
            throw new RuntimeException("Failed to load data.json", e);
        }
    }

    public Card cardByName(String name) {
        for (Card c : deck) if (c.name.equals(name)) return c;
        return null;
    }

    public Spread spreadByName(String name) {
        for (Spread s : spreads) if (s.name.equals(name)) return s;
        return null;
    }

    // ---- Memory (SQLite) ----
    public SQLiteDatabase memoryDb() { return db.getWritableDatabase(); }

    public String getApiKey() { return prefs.getString("api_key", ""); }
    public void setApiKey(String k) { prefs.edit().putString("api_key", k).apply(); }
    public String getLanguage() { return prefs.getString("language", "zh"); }
    public void setLanguage(String l) { prefs.edit().putString("language", l).apply(); }
    public String getEndpoint() { return prefs.getString("endpoint", "https://api.deepseek.com/v1/chat/completions"); }
    public void setEndpoint(String e) { prefs.edit().putString("endpoint", e).apply(); }

    public long saveSession(String title, String question, String spreadName, String cardsJson) {
        // 旧实现先 execSQL INSERT 再 d.insert(...)：execSQL 已插真实行，
        // insert(..., null, null) 又补一条全 NULL 的空行——每条会话/记忆都留垃圾行。
        android.content.ContentValues cv = new android.content.ContentValues();
        cv.put("title", title);
        cv.put("question", question);
        cv.put("spread", spreadName);
        cv.put("cards", cardsJson);
        cv.put("created", System.currentTimeMillis());
        return memoryDb().insert("sessions", null, cv);
    }

    public List<String[]> loadSessions() {
        List<String[]> out = new ArrayList<>();
        SQLiteDatabase d = memoryDb();
        android.database.Cursor c = d.rawQuery("SELECT title,question,spread,cards,created FROM sessions ORDER BY created DESC", null);
        while (c.moveToNext()) {
            String[] row = new String[5];
            for (int i = 0; i < 5; i++) row[i] = c.getString(i);
            out.add(row);
        }
        c.close();
        return out;
    }

    public long saveMemory(String kind, String text) {
        android.content.ContentValues cv = new android.content.ContentValues();
        cv.put("kind", kind);
        cv.put("text", text);
        cv.put("created", System.currentTimeMillis());
        return memoryDb().insert("memory", null, cv);
    }

    public List<String[]> loadMemory(String kind) {
        List<String[]> out = new ArrayList<>();
        SQLiteDatabase d = memoryDb();
        android.database.Cursor c = d.rawQuery("SELECT text,created FROM memory WHERE kind=? ORDER BY created DESC", new String[]{kind});
        while (c.moveToNext()) {
            String[] row = new String[2];
            row[0] = c.getString(0);
            row[1] = String.valueOf(c.getLong(1));
            out.add(row);
        }
        c.close();
        return out;
    }

    static class MemoryDb extends SQLiteOpenHelper {
        MemoryDb(Context c) { super(c, "olivia_memory.db", null, 1); }
        @Override
        public void onCreate(SQLiteDatabase d) {
            d.execSQL("CREATE TABLE sessions(_id INTEGER PRIMARY KEY,title TEXT,question TEXT,spread TEXT,cards TEXT,created INTEGER)");
            d.execSQL("CREATE TABLE memory(_id INTEGER PRIMARY KEY,kind TEXT,text TEXT,created INTEGER)");
            d.execSQL("CREATE INDEX idx_memory_kind ON memory(kind)");
        }
        @Override
        public void onUpgrade(SQLiteDatabase d, int o, int n) {}
    }
}
