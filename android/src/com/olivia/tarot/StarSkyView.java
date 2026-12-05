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
        // Layer configs: [starCount, rotSpeed(deg/ms), twinkleSpeed(ms), twinkleAmp]
        float[][] configs = {
            {18, 0, 2200, 0.8f},   // l1: dense, no rotation, fast twinkle
            {14, 0, 2800, 0.7f},   // l2: medium
            {10, 0.000003f, 3400, 0.65f}, // l3: sparse, very slow rotation
            {8, 0, 4000, 0.6f},    // l4: sparse
            {6, -0.000005f, 4800, 0.55f}, // l5: very sparse, slow counter-rotation
            {4, 0.000004f, 5600, 0.5f},   // l6: 4 stars, slow rotation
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
                s.size = 0.6f + random.nextFloat() * 1.2f;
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

        // Draw veil (radial gradient warm glow at top)
        paint.setShader(null);
        paint.setColor(Color.argb(18, 201, 168, 106));
        canvas.drawRect(0, 0, w, h * 0.35f, paint);

        for (int i = 0; i < LAYERS; i++) {
            StarLayer layer = layers[i];
            layer.rotation += layer.rotSpeed * 16; // ~16ms per frame

            // Twinkle factor
            float twinkle = 0.5f + 0.5f * (float) Math.sin(
                (elapsed / (float) layer.twinkleSpeed) * (float) (Math.PI * 2) + layer.stars[0].phase
            );
            float alpha = 0.3f + layer.twinkleAmp * twinkle;

            paint.setColor(Color.argb((int) (alpha * 255), 232, 226, 214));

            for (Star star : layer.stars) {
                // Individual star phase offset
                float sTwinkle = 0.5f + 0.5f * (float) Math.sin(
                    (elapsed / (float) layer.twinkleSpeed) * (float) (Math.PI * 2) + star.phase
                );
                float a = 0.2f + layer.twinkleAmp * sTwinkle * star.baseAlpha;
                paint.setColor(Color.argb((int) (a * 255), 232, 226, 214));

                float cx = star.x * w;
                float cy = star.y * h;
                // Apply rotation around center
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

        // Schedule next frame
        handler.postDelayed(this::invalidate, 32); // ~30fps
    }

    @Override
    protected void onDetachedFromWindow() {
        super.onDetachedFromWindow();
        handler.removeCallbacksAndMessages(null);
    }
}
