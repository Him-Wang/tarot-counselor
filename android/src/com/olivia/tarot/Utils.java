package com.olivia.tarot;

import android.app.Activity;
import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * Shared helpers: bottom tab bar with icons, safe findViewById.
 *
 * 选中态以前是「背景 #C9A86A + 文字 #C9A86A」，等于看不见字。现在改成
 * 图标与文字统一变色 + 顶部一根 2dp 金线，和网页 .tools button.active 的
 * 「金色小菱形 + 金字」表达一致，不再用整块金底压住文字。
 */
public class Utils {
    private static final int[] ICONS = {
        R.drawable.ic_tab_chat, R.drawable.ic_tab_draw,
        R.drawable.ic_tab_care, R.drawable.ic_tab_archive, R.drawable.ic_tab_settings
    };
    private static final String[] LABELS = {"对话", "抽牌", "关怀", "档案", "设置"};

    private static final int COLOR_ON = 0xFFC9A86A;   // --gold
    private static final int COLOR_OFF = 0xFF918B9F;  // --muted

    /** Rebuild the plain-text tab bar as icon+label tabs and wire navigation. */
    public static void bindTabs(Context ctx, ViewGroup bar, int active,
                                final View.OnClickListener nav) {
        bar.removeAllViews();
        float d = ctx.getResources().getDisplayMetrics().density;
        for (int i = 0; i < 5; i++) {
            final boolean on = (i == active);

            // 每一项是一个竖向容器：顶部 2dp 指示线 + 图标 + 文字
            LinearLayout tab = new LinearLayout(ctx);
            tab.setOrientation(LinearLayout.VERTICAL);
            tab.setGravity(Gravity.CENTER_HORIZONTAL);
            tab.setLayoutParams(new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.MATCH_PARENT, 1));

            View indicator = new View(ctx);
            LinearLayout.LayoutParams indLp = new LinearLayout.LayoutParams(
                Math.round(18 * d), Math.round(2 * d));
            indicator.setLayoutParams(indLp);
            indicator.setBackgroundColor(on ? COLOR_ON : 0x00000000);
            tab.addView(indicator);

            ImageView icon = new ImageView(ctx);
            icon.setImageResource(ICONS[i]);
            int iconSize = Math.round(20 * d);
            LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(iconSize, iconSize);
            ilp.topMargin = Math.round(6 * d);
            icon.setLayoutParams(ilp);
            icon.setColorFilter(on ? COLOR_ON : COLOR_OFF);
            tab.addView(icon);

            TextView label = new TextView(ctx);
            label.setText(LABELS[i]);
            label.setTextSize(11);
            label.setTextColor(on ? COLOR_ON : COLOR_OFF);
            label.setPadding(0, Math.round(3 * d), 0, 0);
            label.setIncludeFontPadding(false);
            tab.addView(label);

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
        a.overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out);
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
}
