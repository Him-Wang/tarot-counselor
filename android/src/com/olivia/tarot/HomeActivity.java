package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

/**
 * 对话首页。视觉对齐网页窄屏：
 * 一条居中的宋体问候（22sp）+ 一行等宽小注，而不是原来那 7 条写死的示例对话。
 */
public class HomeActivity extends Activity {
    private static final String SYSTEM_PROMPT =
        "你是奥莉薇娅（Olivia），一位本地优先的塔罗咨询师。你说话温和、克制、不预测具体事件/日期/输赢/生死，"
        + "不做医疗、法律、财务建议，不通灵，不替用户做决定。遇到危机表达先给关怀与求助资源，不发牌、不解读。"
        + "用户要求抽牌时，引导他去抽牌页；解读时按「原本牌意→牌阵位置→你的问题→你的情境」四层来说，"
        + "最后给一句可执行的下一步。回复用简体中文，简洁，不超过 200 字，除非用户要求展开。";

    private DataManager dm;
    private LlmClient llm;
    private String selectedSpread = "二选一";
    private boolean spreadSheetOpen = false;
    private final List<LlmClient.ChatMessage> history = new ArrayList<>();
    private TextView streamingReply;
    private StringBuilder streamBuf;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_home);
        dm = DataManager.get(this);
        llm = new LlmClient(dm);

        final View sheet = findViewById(R.id.spreadSheet);
        final TextView fab = findViewById(R.id.spreadFab);

        fab.setOnClickListener(v -> {
            spreadSheetOpen = !spreadSheetOpen;
            sheet.setVisibility(spreadSheetOpen ? View.VISIBLE : View.GONE);
        });

        findViewById(R.id.convoScroll).setOnClickListener(v -> {
            if (spreadSheetOpen) {
                spreadSheetOpen = false;
                sheet.setVisibility(View.GONE);
            }
        });

        View.OnClickListener pickListener = v -> {
            int id = v.getId();
            if (id == R.id.spreadPick1) selectedSpread = "单张";
            else if (id == R.id.spreadPick2) selectedSpread = "三张";
            else if (id == R.id.spreadPick3) selectedSpread = "二选一";
            syncSpreadPicks(id);
            // 选完就收起，让输入区与 TabBar 重新露出来（对齐网页弹层的点选即关闭）
            spreadSheetOpen = false;
            sheet.setVisibility(View.GONE);
        };
        findViewById(R.id.spreadPick1).setOnClickListener(pickListener);
        findViewById(R.id.spreadPick2).setOnClickListener(pickListener);
        findViewById(R.id.spreadPick3).setOnClickListener(pickListener);
        syncSpreadPicks(R.id.spreadPick3);

        findViewById(R.id.sendBtn).setOnClickListener(v -> onSend());

        findViewById(R.id.newSessionBtn).setOnClickListener(v -> {
            history.clear();
            LinearLayout convo = convoBox();
            convo.removeAllViews();
            welcome(convo);
        });

        Utils.bindTabs(this, 0);

        welcome(convoBox());

        // Restore last real session as the visible conversation start
        List<String[]> sessions = dm.loadSessions();
        if (!sessions.isEmpty()) {
            String[] last = sessions.get(0);
            LinearLayout convo = convoBox();
            appendTurn(convo, "你", last[1], true);
            appendTurn(convo, "奥莉薇娅", "上一次的问题还留在这里。想继续，还是重新开始？", false);
        }
    }

    /** 高亮当前选中的牌阵：金底深字 vs 暗底浅字。 */
    private void syncSpreadPicks(int activeId) {
        int[] ids = {R.id.spreadPick1, R.id.spreadPick2, R.id.spreadPick3};
        for (int pid : ids) {
            TextView p = findViewById(pid);
            if (p == null) continue;
            boolean on = (pid == activeId);
            p.setBackgroundResource(on ? R.drawable.btn_gold : R.drawable.btn_quiet);
            p.setTextColor(getColorCompat(on ? R.color.on_gold : R.color.text_2));
        }
    }

    private int getColorCompat(int res) {
        return getResources().getColor(res, getTheme());
    }

    private LinearLayout convoBox() {
        return findViewById(R.id.convoBox);
    }

    /** 网页的空会话开场：一句宋体问候 + 一行等宽小注。 */
    private void welcome(LinearLayout convo) {
        LinearLayout block = new LinearLayout(this);
        block.setOrientation(LinearLayout.VERTICAL);
        block.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        blp.setMargins(0, dp(8), 0, dp(8));
        block.setLayoutParams(blp);

        TextView who = new TextView(this);
        who.setText("OLIVIA");
        who.setTextColor(getColorCompat(R.color.gold));
        who.setTextSize(12);
        who.setLetterSpacing(0.3f);
        who.setGravity(Gravity.CENTER);
        block.addView(who);

        TextView bub = new TextView(this);
        bub.setText("你好，我是 Olivia（奥莉薇娅）。\n坐吧，慢慢说——今天是什么把你带到我这儿来的？");
        bub.setTextColor(getColorCompat(R.color.text_bright));
        bub.setTextSize(22);
        bub.setTypeface(Typeface.SERIF);
        bub.setLineSpacing(dp(10), 1.0f);
        bub.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams bplp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        bplp.setMargins(0, dp(18), 0, 0);
        bub.setLayoutParams(bplp);
        block.addView(bub);

        TextView note = new TextView(this);
        note.setText("78 张牌 · 牌义与牌阵都在本地");
        note.setTextColor(getColorCompat(R.color.muted_2));
        note.setTextSize(12);
        note.setLetterSpacing(0.2f);
        note.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams nlp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nlp.setMargins(0, dp(24), 0, 0);
        nlp.gravity = Gravity.CENTER_HORIZONTAL;
        note.setLayoutParams(nlp);
        block.addView(note);

        convo.addView(block);
    }

    private void onSend() {
        EditText input = findViewById(R.id.questionInput);
        String msg = input.getText().toString().trim();
        if (msg.isEmpty()) {
            input.setError("说点什么吧");
            return;
        }
        input.setText("");
        LinearLayout convo = convoBox();
        appendTurn(convo, "你", msg, true);

        if (wantsDraw(msg)) {
            Intent i = new Intent(this, DrawActivity.class);
            i.putExtra("question", msg);
            i.putExtra("spread", selectedSpread);
            startActivity(i);
            return;
        }

        if (dm.getApiKey() == null || dm.getApiKey().isEmpty()) {
            appendTurn(convo, "奥莉薇娅",
                "还没有接上模型。去「设置」里填入 DeepSeek API Key，我就能在本地直接回答你；\n"
                + "没有 key 也可以先抽牌，牌义是本地算的，不联网。", false);
            return;
        }

        // 危机闸门（代码级，早于 LLM 调用）：命中就只给关怀与求助资源，不调模型。
        String crisis = SafetyGate.check(msg);
        if (crisis != null) {
            appendTurn(convo, "奥莉薇娅", crisis, false);
            return;
        }

        final TextView reply = appendTurn(convo, "奥莉薇娅", "", false);
        streamingReply = reply;
        streamBuf = new StringBuilder();
        llm.chat(SYSTEM_PROMPT, msg, history, new LlmClient.Callback() {
            @Override public void onToken(String text) {
                streamBuf.append(text);
                streamingReply.setText(streamBuf.toString());
            }
            @Override public void onDone(String fullText) {
                streamingReply.setText(fullText);
                history.add(new LlmClient.ChatMessage("user", msg));
                history.add(new LlmClient.ChatMessage("assistant", fullText));
                dm.saveMemory("chat", msg.length() > 80 ? msg.substring(0, 80) + "…" : msg);
            }
            @Override public void onError(String err) {
                streamingReply.setText("这次没连上：" + err + "\n检查网络，或去设置里确认 API Key。");
            }
        });
    }

    private boolean wantsDraw(String msg) {
        return msg.contains("抽牌") || msg.contains("抽个牌") || msg.contains("占卜")
            || msg.contains("摆牌") || msg.contains("看看牌") || msg.contains("牌阵");
    }

    /** Append one conversation turn. Returns the body TextView so streaming can update it. */
    private TextView appendTurn(LinearLayout convo, String who, String text, boolean isUser) {
        LinearLayout turn = new LinearLayout(this);
        turn.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, dp(14));
        turn.setLayoutParams(lp);
        turn.setGravity(isUser ? Gravity.END : Gravity.START);

        TextView whoTv = new TextView(this);
        whoTv.setText(who);
        whoTv.setTextColor(getColorCompat(R.color.gold));
        whoTv.setTextSize(11);
        whoTv.setLetterSpacing(0.18f);
        turn.addView(whoTv);

        TextView body = new TextView(this);
        body.setText(text);
        body.setTextColor(getColorCompat(isUser ? R.color.text : R.color.text_2));
        body.setTextSize(15);
        body.setLineSpacing(dp(6), 1.0f);
        body.setPadding(0, dp(6), 0, 0);
        turn.addView(body);

        convo.addView(turn);
        ScrollView sv = findViewById(R.id.convoScroll);
        sv.post(() -> sv.fullScroll(View.FOCUS_DOWN));
        return body;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
