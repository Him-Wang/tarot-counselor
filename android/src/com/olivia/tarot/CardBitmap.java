package com.olivia.tarot;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.LruCache;
import android.widget.ImageView;

import java.io.InputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 异步、降采样、带内存缓存的牌图加载器。
 *
 * 之前 DrawActivity / ReadingActivity 都在主线程里同步
 * {@code BitmapFactory.decodeStream(getAssets().open(...))}，每张 420×727 的 JPEG
 * 都要在 UI 线程解一次，抽 6 张就卡一下，滚动解读也卡——这就是「内容卡」的主因。
 * 这里改成后台线程解码 + LruCache 缓存 + 按目标尺寸 inSampleSize 降采样，主线程只负责贴图。
 */
public final class CardBitmap {
    private static final ExecutorService EXEC = Executors.newFixedThreadPool(2);
    private static final LruCache<String, Bitmap> CACHE = new LruCache<String, Bitmap>(
        (int) (Runtime.getRuntime().maxMemory() / 8)) {
        @Override protected int sizeOf(String k, Bitmap b) { return b.getByteCount(); }
    };

    private CardBitmap() {}

    /** 后台加载 assets 里的一张牌图，加载完回主线程贴到 target（ImageView 的 tag 存路径防错位）。 */
    public static void load(final Context ctx, final String assetPath,
                            final ImageView target, final int targetW, final int targetH) {
        target.setTag(assetPath);
        Bitmap hit = CACHE.get(assetPath);
        if (hit != null) {
            target.setImageBitmap(hit);
            return;
        }
        EXEC.execute(() -> {
            Bitmap b = decode(ctx, assetPath, targetW, targetH);
            if (b != null) CACHE.put(assetPath, b);
            final Bitmap fb = b;
            target.post(() -> {
                if (assetPath.equals(target.getTag())) target.setImageBitmap(fb);
            });
        });
    }

    private static Bitmap decode(Context ctx, String path, int tw, int th) {
        String p = path.startsWith("cards/") ? path.substring(6) : path;
        try {
            BitmapFactory.Options o = new BitmapFactory.Options();
            o.inJustDecodeBounds = true;
            try (InputStream is = ctx.getAssets().open(p)) {
                BitmapFactory.decodeStream(is, null, o);
            }
            int sample = 1;
            while (o.outWidth / (sample * 2) >= tw && o.outHeight / (sample * 2) >= th) {
                sample *= 2;
            }
            BitmapFactory.Options o2 = new BitmapFactory.Options();
            o2.inSampleSize = sample;
            o2.inPreferredConfig = Bitmap.Config.RGB_565;
            try (InputStream is2 = ctx.getAssets().open(p)) {
                return BitmapFactory.decodeStream(is2, null, o2);
            }
        } catch (Exception e) {
            return null;
        }
    }
}
