package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.GridView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

public class SpreadsActivity extends Activity {
    private DataManager dm;
    private List<String> categories = new ArrayList<>();
    private int selectedCat = -1;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_spreads);
        dm = DataManager.get(this);

        // Collect categories
        String lastCat = "";
        for (Spread s : dm.spreads) {
            if (!s.category.equals(lastCat)) {
                lastCat = s.category;
                categories.add(lastCat);
            }
        }

        // Tablet layout: categoryList (left) + spreadGrid (right)
        LinearLayout categoryList = findViewById(R.id.categoryList);
        if (categoryList != null) {
            for (int i = 0; i < categories.size(); i++) {
                final int idx = i;
                TextView cat = new TextView(this);
                cat.setText(categories.get(i));
                cat.setTextColor(Color.parseColor(i == 0 ? "#c9a84c" : "#918b9f"));
                cat.setTextSize(14);
                cat.setPadding(12, 12, 12, 12);
                cat.setOnClickListener(v -> selectCategory(idx));
                categoryList.addView(cat);
            }
            if (!categories.isEmpty()) selectCategory(0);
        } else {
            // Phone layout: single list with all spreads grouped by category
            LinearLayout container = findViewById(R.id.spreadsContainer);
            lastCat = "";
            for (Spread s : dm.spreads) {
                if (!s.category.equals(lastCat)) {
                    lastCat = s.category;
                    TextView cat = new TextView(this);
                    cat.setText(s.category);
                    cat.setTextColor(Color.parseColor("#c9a84c"));
                    cat.setTextSize(14);
                    cat.setPadding(0, 16, 0, 8);
                    container.addView(cat);
                }
                LinearLayout item = new LinearLayout(this);
                item.setOrientation(LinearLayout.VERTICAL);
                item.setPadding(0, 8, 0, 8);

                TextView name = new TextView(this);
                name.setText(s.name + "（" + s.positions.length + " 张牌）");
                name.setTextColor(Color.parseColor("#e8e6f0"));
                name.setTextSize(15);
                name.setTypeface(android.graphics.Typeface.SERIF);

                TextView desc = new TextView(this);
                desc.setText(s.desc);
                desc.setTextColor(Color.parseColor("#6b6b7b"));
                desc.setTextSize(12);
                desc.setPadding(0, 4, 0, 0);

                item.addView(name);
                item.addView(desc);
                container.addView(item);
            }
        }

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }

    private void selectCategory(int idx) {
        selectedCat = idx;
        String cat = categories.get(idx);
        TextView title = findViewById(R.id.spreadTitle);
        if (title != null) title.setText(cat);

        TextView desc = findViewById(R.id.spreadDesc);
        if (desc != null) {
            Spread first = null;
            for (Spread s : dm.spreads) {
                if (s.category.equals(cat)) { first = s; break; }
            }
            if (first != null) desc.setText(first.desc);
        }

        GridView grid = findViewById(R.id.spreadGrid);
        if (grid != null) {
            List<Spread> catSpreads = new ArrayList<>();
            for (Spread s : dm.spreads) {
                if (s.category.equals(cat)) catSpreads.add(s);
            }
            grid.setAdapter(new SpreadAdapter(this, catSpreads));
            grid.setOnItemClickListener((parent, view, pos, id) -> {
                Spread s = catSpreads.get(pos);
                Intent i = new Intent(this, DrawActivity.class);
                i.putExtra("spread", s.name);
                startActivity(i);
            });
        }

        // Update category highlight
        LinearLayout categoryList = findViewById(R.id.categoryList);
        if (categoryList != null) {
            for (int i = 0; i < categoryList.getChildCount(); i++) {
                View child = categoryList.getChildAt(i);
                if (child instanceof TextView) {
                    ((TextView) child).setTextColor(
                        Color.parseColor(i == idx ? "#c9a84c" : "#918b9f"));
                }
            }
        }
    }

    private static class SpreadAdapter extends ArrayAdapter<Spread> {
        SpreadAdapter(Activity ctx, List<Spread> items) {
            super(ctx, 0, items);
        }

        @Override
        public View getView(int pos, View convertView, android.view.ViewGroup parent) {
            Spread s = getItem(pos);
            LinearLayout item = new LinearLayout(getContext());
            item.setOrientation(LinearLayout.VERTICAL);
            item.setPadding(12, 12, 12, 12);
            item.setBackgroundColor(Color.parseColor("#1a1626"));

            TextView name = new TextView(getContext());
            name.setText(s.name);
            name.setTextColor(Color.parseColor("#e8e6f0"));
            name.setTextSize(14);
            name.setTypeface(android.graphics.Typeface.SERIF);

            TextView count = new TextView(getContext());
            count.setText(s.positions.length + " 张牌");
            count.setTextColor(Color.parseColor("#918b9f"));
            count.setTextSize(11);
            count.setPadding(0, 4, 0, 0);

            item.addView(name);
            item.addView(count);
            return item;
        }
    }
}
