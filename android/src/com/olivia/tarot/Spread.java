package com.olivia.tarot;

import org.json.JSONArray;
import org.json.JSONObject;

/** One of 39 spreads. */
public class Spread {
    public final String name;
    public final String category;
    public final String desc;
    public final Position[] positions;

    static class Position {
        final String name;
        final String question;
        Position(JSONObject o) {
            name = o.optString("name");
            question = o.optString("question");
        }
    }

    Spread(JSONObject o) {
        name = o.optString("name");
        category = o.optString("category");
        desc = o.optString("desc");
        JSONArray arr = o.optJSONArray("positions");
        positions = new Position[arr.length()];
        for (int i = 0; i < arr.length(); i++)
            positions[i] = new Position(arr.optJSONObject(i));
    }
}
