package com.olivia.tarot;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

/** Objective random draw — model can never pick or swap cards. */
public class DrawEngine {
    private final DataManager dm;
    // SecureRandom（OS 熵，不可复现）——旧实现用 java.util.Random：可预测的 LCG，
    // 与 web 端「内核熵真随机、不可复现」的核心声明不符。
    private final Random rng = new java.security.SecureRandom();

    static class DrawnCard {
        Card card;
        boolean reversed;
        int position;  // index in spread
        String positionName;
        String positionQuestion;
    }

    DrawEngine(DataManager dm) { this.dm = dm; }

    /** Draw n cards for a spread, no repeats, random orientation. */
    public List<DrawnCard> draw(Spread spread) {
        List<Card> pool = new ArrayList<>(dm.deck);
        Collections.shuffle(pool, rng);
        List<DrawnCard> result = new ArrayList<>();
        for (int i = 0; i < spread.positions.length; i++) {
            DrawnCard dc = new DrawnCard();
            dc.card = pool.get(i % pool.size());
            dc.reversed = rng.nextBoolean();
            dc.position = i;
            dc.positionName = spread.positions[i].name;
            dc.positionQuestion = spread.positions[i].question;
            result.add(dc);
        }
        return result;
    }

    /** Single card draw (daily card). */
    public DrawnCard drawSingle() {
        List<Card> pool = new ArrayList<>(dm.deck);
        Collections.shuffle(pool, rng);
        DrawnCard dc = new DrawnCard();
        dc.card = pool.get(0);
        dc.reversed = rng.nextBoolean();
        dc.position = 0;
        dc.positionName = "指引";
        dc.positionQuestion = "针对这个问题的核心指引。";
        return dc;
    }
}
