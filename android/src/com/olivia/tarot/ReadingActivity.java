package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

public class ReadingActivity extends Activity {
    private DataManager dm;
    private LlmClient llm;
    private String question;
    private String spreadName;
    private List<DrawEngine.DrawnCard> drawn;
    private List<LlmClient.ChatMessage> history = new ArrayList<>();
    private TextView readingText;
    private ProgressBar progressBar;

    public static Intent newIntent(Activity ctx, String question, String spreadName,
                                   List<DrawEngine.DrawnCard> drawn) {
        Intent i = new Intent(ctx, ReadingActivity.class);
        i.putExtra("question", question);
        i.putExtra("spread", spreadName);
        i.putExtra("cards", new ArrayList<>(drawn)); // Parcelable not needed; we re-draw via JSON
        return i;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_reading);
        dm = DataManager.get(this);
        llm = new LlmClient(dm);

        question = getIntent().getStringExtra("question");
        spreadName = getIntent().getStringExtra("spread");
        // Reconstruct drawn cards from spread + question (deterministic not required; re-draw)
        Spread spread = dm.spreadByName(spreadName);
        if (spread == null) spread = dm.spreads.get(0);
        DrawEngine engine = new DrawEngine(dm);
        drawn = engine.draw(spread);

        readingText = findViewById(R.id.readingText);
        progressBar = findViewById(R.id.progressBar);

        findViewById(R.id.questionTitle).setVisibility(View.GONE);
        TextView q = findViewById(R.id.questionTitle);
        q.setText("问题：" + question);
        q.setVisibility(View.VISIBLE);
        ((TextView) findViewById(R.id.spreadTitle)).setText(spreadName + " · " + drawn.size() + " 张牌");

        // Populate detail list (right pane in tablet, or below in phone)
        LinearLayout detailList = findViewById(R.id.detailList);
        if (detailList != null) {
            for (int i = 0; i < drawn.size(); i++) {
                DrawEngine.DrawnCard dc = drawn.get(i);
                LinearLayout card = new LinearLayout(this);
                card.setOrientation(LinearLayout.VERTICAL);
                card.setPadding(12, 12, 12, 12);
                card.setBackgroundColor(Color.parseColor("#1a1626"));

                TextView pos = new TextView(this);
                pos.setText((i + 1) + ". " + dc.positionName + " · " + dc.card.name + (dc.reversed ? "（逆位）" : "（正位）"));
                pos.setTextColor(Color.parseColor("#c9a84c"));
                pos.setTextSize(13);
                card.addView(pos);

                TextView meaning = new TextView(this);
                meaning.setText(dc.reversed ? dc.card.reversed : dc.card.upright);
                meaning.setTextColor(Color.parseColor("#ece8df"));
                meaning.setTextSize(12);
                meaning.setPadding(0, 4, 0, 0);
                card.addView(meaning);

                if (i < drawn.size() - 1) {
                    View gap = new View(this);
                    gap.setLayoutParams(new LinearLayout.LayoutParams(
                        LinearLayout.LayoutParams.MATCH_PARENT, 8));
                    card.addView(gap);
                }
                detailList.addView(card);
            }
        }

        // Build card context
        StringBuilder ctx = new StringBuilder();
        ctx.append("牌阵：").append(spreadName).append("\n");
        for (DrawEngine.DrawnCard dc : drawn) {
            ctx.append(dc.positionName).append("（").append(dc.positionQuestion).append("）：")
                .append(dc.card.name).append(dc.reversed ? "（逆位）" : "（正位）")
                .append(" — ").append(dc.reversed ? dc.card.reversed : dc.card.upright).append("\n");
        }

        String systemPrompt = "你是 Olivia，奥莉薇娅，一位塔罗咨询师。"
            + "用温暖、清晰的中文解读牌面。"
            + "解读结构：原本牌意 → 牌阵位置 → 你的问题 → 你的情境。"
            + "不预测具体事件、日期、输赢或生死。不做医疗、法律、财务建议。不替人做决定。"
            + "如果用户表达危机倾向，优先关心人，不发牌不调模型。";

        String userMsg = "问题：" + question + "\n\n" + ctx;

        // Safety gate
        String crisis = SafetyGate.check(question);
        if (crisis != null) {
            readingText.setText(crisis);
            progressBar.setVisibility(View.GONE);
            return;
        }

        progressBar.setVisibility(View.VISIBLE);
        llm.chat(systemPrompt, userMsg, history, new LlmClient.Callback() {
            @Override public void onToken(String t) {
                readingText.append(t);
            }
            @Override public void onDone(String full) {
                progressBar.setVisibility(View.GONE);
                history.add(new LlmClient.ChatMessage("user", userMsg));
                history.add(new LlmClient.ChatMessage("assistant", full));
                dm.saveSession(question, question, spreadName, drawn.toString());
                dm.saveMemory("reading", full);
            }
            @Override public void onError(String err) {
                progressBar.setVisibility(View.GONE);
                readingText.setText("解读失败：" + err);
            }
        });

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }
}
