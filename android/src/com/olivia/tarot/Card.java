package com.olivia.tarot;

import org.json.JSONArray;
import org.json.JSONObject;

/** One of 78 RWS cards. */
public class Card {
    public final String name;
    public final String suit;   // "major" | "wands" | "cups" | "swords" | "pentacles"
    public final int rank;       // index within suit, or 0-21 for majors
    public final String image;   // relative path in assets
    public final String upright;
    public final String reversed;

    Card(JSONObject o) {
        name = o.optString("name");
        suit = o.optString("suit");
        rank = o.optInt("rank");
        image = o.optString("image");
        upright = o.optString("upright");
        reversed = o.optString("reversed");
    }
}
