package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

public class SpreadsActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_spreads);
        dm = DataManager.get(this);

        // Bind the 39 spread cards to the real spread list (name + click to draw).
        int bound = 0;
        for (int i = 0; i < dm.spreads.size(); i++) {
            int id = getResources().getIdentifier("sp_card_" + (i + 1), "id", getPackageName());
            if (id == 0) continue;
            View card = findViewById(id);
            if (card == null) continue;
            final Spread s = dm.spreads.get(i);
            bound++;

            TextView nm = card.findViewById(getResources().getIdentifier("sp_nm_" + (i + 1), "id", getPackageName()));
            if (nm != null) nm.setText(s.name);

            card.setOnClickListener(v -> {
                Intent it = new Intent(this, DrawActivity.class);
                it.putExtra("spread", s.name);
                startActivity(it);
            });
        }

        View goBtn = findViewById(R.id.sp_side_draw);
        if (goBtn != null) {
            goBtn.setOnClickListener(v -> startActivity(new Intent(this, DrawActivity.class).putExtra("spread", "二选一")));
        }

        TextView meta = findViewById(R.id.sp_topbar_meta);
        if (meta != null) meta.setText(bound + " 种");

        // Compact the top-right CTA and let the category chips scroll sideways.
        View drawCta = findViewById(R.id.sp_topbar_draw);
        if (drawCta != null) {
            drawCta.setPadding(0, 0, 0, 0);
            ViewGroup.LayoutParams lp = drawCta.getLayoutParams();
            lp.width = dp(74);
            lp.height = dp(32);
            drawCta.setLayoutParams(lp);
            if (drawCta instanceof TextView) {
                ((TextView) drawCta).setTextSize(12);
                ((TextView) drawCta).setText("抽牌");
                ((TextView) drawCta).setGravity(android.view.Gravity.CENTER);
            }
        }
        rebuildCats();

        Utils.bindTabs(this, 1);
    }

    private void rebuildCats() {
        LinearLayout cats = findViewById(R.id.sp_cats);
        if (cats == null) return;
        ViewGroup parent = (ViewGroup) cats.getParent();
        if (parent == null) return;
        int idx = parent.indexOfChild(cats);
        ViewGroup.LayoutParams lp = cats.getLayoutParams();
        parent.removeView(cats);

        String[][] data = {
            {"日常与自省", "8"}, {"选择与方向", "7"}, {"关系", "6"},
            {"深挖与结构", "11"}, {"时机与事件", "4"}, {"工作与财务", "3"}
        };
        android.widget.HorizontalScrollView hsv = new android.widget.HorizontalScrollView(this);
        hsv.setHorizontalScrollBarEnabled(false);
        hsv.setLayoutParams(lp);
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        for (int i = 0; i < data.length; i++) {
            TextView chip = new TextView(this);
            chip.setText(data[i][0] + " " + data[i][1]);
            chip.setTextSize(11);
            chip.setGravity(android.view.Gravity.CENTER);
            chip.setPadding(dp(12), 0, dp(12), 0);
            android.graphics.drawable.GradientDrawable g = new android.graphics.drawable.GradientDrawable();
            g.setCornerRadius(dp(8));
            g.setColor(i == 0 ? C(R.color.gold) : C(R.color.panel_4));
            chip.setBackground(g);
            chip.setTextColor(i == 0 ? C(R.color.bg) : C(R.color.text_2));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(32));
            clp.setMargins(0, 0, dp(6), 0);
            chip.setLayoutParams(clp);
            final int gi = i;
            chip.setOnClickListener(v -> {
                for (int k = 0; k < row.getChildCount(); k++) {
                    View c = row.getChildAt(k);
                    if (c instanceof TextView) {
                        boolean on = k == gi;
                        ((TextView) c).setTextColor(on ? C(R.color.bg) : C(R.color.text_2));
                        android.graphics.drawable.GradientDrawable gg = new android.graphics.drawable.GradientDrawable();
                        gg.setCornerRadius(dp(8));
                        gg.setColor(on ? C(R.color.gold) : C(R.color.panel_4));
                        c.setBackground(gg);
                    }
                }
            });
            row.addView(chip);
        }
        hsv.addView(row);
        parent.addView(hsv, idx);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private int C(int res) { return getResources().getColor(res, getTheme()); }
}
