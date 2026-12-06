package com.olivia.tarot;

import android.app.Activity;
import android.content.Context;
import android.graphics.Color;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Shared helpers: bottom tab bar with icons, safe findViewById. */
public class Utils {
    private static final int[] ICONS = {
        R.drawable.ic_tab_chat, R.drawable.ic_tab_draw,
        R.drawable.ic_tab_care, R.drawable.ic_tab_archive, R.drawable.ic_tab_settings
    };
    private static final String[] LABELS = {"对话", "抽牌", "关怀", "档案", "设置"};

    /** Rebuild the plain-text tab bar as icon+label tabs and wire navigation. */
    public static void bindTabs(Context ctx, ViewGroup bar, int active,
                                final View.OnClickListener nav) {
        bar.removeAllViews();
        for (int i = 0; i < 5; i++) {
            LinearLayout tab = new LinearLayout(ctx);
            tab.setOrientation(LinearLayout.VERTICAL);
            tab.setGravity(android.view.Gravity.CENTER);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.MATCH_PARENT, 1);
            tab.setLayoutParams(lp);

            ImageView icon = new ImageView(ctx);
            icon.setImageResource(ICONS[i]);
            int iconSize = Math.round(20 * ctx.getResources().getDisplayMetrics().density);
            LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(iconSize, iconSize);
            icon.setLayoutParams(ilp);
            boolean on = (i == active);
            icon.setColorFilter(on ? 0xFFC9A86A : 0xFF918B9F);
            tab.addView(icon);

            TextView label = new TextView(ctx);
            label.setText(LABELS[i]);
            label.setTextSize(10);
            label.setTextColor(on ? 0xFFC9A86A : 0xFF918B9F);
            label.setPadding(0, 4, 0, 0);
            tab.addView(label);

            final int idx = i;
            tab.setOnClickListener(v -> {
                if (nav != null) nav.onClick(v);
            });
            bar.addView(tab);
        }
    }

    public static View safe(Activity a, int id) {
        try { return a.findViewById(id); } catch (Exception e) { return null; }
    }

    /** Navigate to the tab at index 0..4 (对话/抽牌/关怀/档案/设置). */
    public static void nav(Activity a, int idx) {
        Class<?> target = null;
        switch (idx) {
            case 0: target = HomeActivity.class; break;
            case 1: target = DrawActivity.class; break;
            case 2: target = CareActivity.class; break;
            case 3: target = ArchiveActivity.class; break;
            case 4: target = SettingsActivity.class; break;
        }
        if (target == null) return;
        if (target.isInstance(a)) return;
        a.startActivity(new android.content.Intent(a, target));
        a.finish();
    }

    /** Bind tabs and route clicks through nav(). */
    public static void bindTabs(Activity a, int active) {
        ViewGroup bar = a.findViewById(R.id.bottomBar);
        if (bar == null) return;
        final ViewGroup b = bar;
        bindTabs(a, b, active, v -> {
            int idx = b.indexOfChild(v);
            nav(a, idx);
        });
    }

    /** Build a fresh bottom tab bar (56dp) bound to nav(). */
    public static class Tabs {
        private final Activity a;
        private final int active;
        public Tabs(Activity a, int active) { this.a = a; this.active = active; }

        public View create() {
            LinearLayout bar = new LinearLayout(a);
            bar.setOrientation(LinearLayout.HORIZONTAL);
            bar.setBackgroundColor(0xFF0C0A13);
            float d = a.getResources().getDisplayMetrics().density;
            bar.setLayoutParams(new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, Math.round(56 * d)));
            bindTabs(a, bar, active, v -> nav(a, bar.indexOfChild(v)));
            return bar;
        }
    }
}
