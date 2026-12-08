package com.olivia.tarot;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.os.Handler;
import android.os.Looper;
import android.view.View;

import java.util.Random;

/**
 * Star sky background view - replicates the CSS .sky system:
 * 6 layers of twinkling stars, outer layers slowly rotate.
 * Each layer has different star density and twinkle speed.
 */
public class StarSkyView extends View {
    private static final int LAYERS = 6;
    private final StarLayer[] layers = new StarLayer[LAYERS];
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Random random = new Random();
    private float density;
    private long startTime;

    private static class Star {
        float x, y, size, baseAlpha, phase;
    }

    private static class StarLayer {
        Star[] stars;
        float rotation; // degrees
        float rotSpeed; // degrees per ms
        int twinkleSpeed; // ms per twinkle cycle
        float twinkleAmp; // opacity swing amplitude
    }

    public StarSkyView(Context context) {
        super(context);
        init();
    }

    public StarSkyView(Context context, android.util.AttributeSet attrs) {
        super(context, attrs);
        init();
    }

    private void init() {
        startTime = System.currentTimeMillis();
        density = getResources().getDisplayMetrics().density;
        // Layer configs: [starCount, rotSpeed(deg/ms), twinkleSpeed(ms), twinkleAmp]
        float[][] configs = {
            {26, 0, 2200, 0.8f},        // l1: dense, no rotation, fast twinkle
            {20, 0, 2800, 0.7f},        // l2: medium
            {14, 0.000003f, 3400, 0.65f}, // l3: sparse, very slow rotation
            {11, 0, 4000, 0.6f},        // l4: sparse
            {8, -0.000005f, 4800, 0.55f}, // l5: very sparse, slow counter-rotation
            {6, 0.000004f, 5600, 0.5f},   // l6: 4 stars, slow rotation
        };

        for (int i = 0; i < LAYERS; i++) {
            StarLayer layer = new StarLayer();
            layer.stars = new Star[(int) configs[i][0]];
            layer.rotation = 0;
            layer.rotSpeed = configs[i][1];
            layer.twinkleSpeed = (int) configs[i][2];
            layer.twinkleAmp = configs[i][3];
            for (int j = 0; j < layer.stars.length; j++) {
                Star s = new Star();
                s.x = random.nextFloat();
                s.y = random.nextFloat();
                s.size = (0.6f + random.nextFloat() * 1.4f) * density;
                s.baseAlpha = 0.3f + random.nextFloat() * 0.5f;
                s.phase = random.nextFloat() * (float) (Math.PI * 2);
                layer.stars[j] = s;
            }
            layers[i] = layer;
        }
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        long now = System.currentTimeMillis();
        long elapsed = now - startTime;
        float w = getWidth();
        float h = getHeight();

        // 顶部暖金 veil：柔和的径向光晕（中心亮、往外淡）
        paint.setShader(null);
        android.graphics.RadialGradient veil = new android.graphics.RadialGradient(
            w / 2f, 0, h * 0.7f,
            new int[]{Color.argb(30, 201, 168, 106), Color.argb(0, 201, 168, 106)},
            null, android.graphics.Shader.TileMode.CLAMP);
        paint.setShader(veil);
        canvas.drawRect(0, 0, w, h, paint);
        paint.setShader(null);

        // 每层星点独立闪烁相位
        for (int i = 0; i < LAYERS; i++) {
            StarLayer layer = layers[i];
            layer.rotation += layer.rotSpeed * 66;

            for (Star star : layer.stars) {
                float sTwinkle = 0.5f + 0.5f * (float) Math.sin(
                    (elapsed / (float) layer.twinkleSpeed) * (float) (Math.PI * 2) + star.phase);
                float a = 0.12f + layer.twinkleAmp * sTwinkle * star.baseAlpha;
                if (a > 0.9f) a = 0.9f;
                paint.setColor(Color.argb((int) (a * 255), 232, 226, 214));

                float cx = star.x * w;
                float cy = star.y * h;
                if (layer.rotSpeed != 0) {
                    float dx = cx - w / 2f;
                    float dy = cy - h / 2f;
                    float rad = (float) Math.toRadians(layer.rotation);
                    float cos = (float) Math.cos(rad);
                    float sin = (float) Math.sin(rad);
                    cx = w / 2f + dx * cos - dy * sin;
                    cy = h / 2f + dx * sin + dy * cos;
                }
                canvas.drawCircle(cx, cy, star.size, paint);
            }
        }

        // Schedule next frame —— 星空闪烁 15fps 足够，留出主线程给滚动/解码。
        handler.postDelayed(this::invalidate, 66);
    }

    @Override
    protected void onDetachedFromWindow() {
        super.onDetachedFromWindow();
        handler.removeCallbacksAndMessages(null);
    }
}
