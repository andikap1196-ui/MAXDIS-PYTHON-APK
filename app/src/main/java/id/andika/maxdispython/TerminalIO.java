package id.andika.maxdispython;

import android.os.Handler;
import android.os.Looper;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class TerminalIO {
    private static String appFilesDir;

    public static void setAppFilesDir(String path) {
        appFilesDir = path;
    }

    public static String getAppFilesDir() {
        return appFilesDir;
    }

    public interface OutputListener {
        void onOutput(String text);
    }

    public static OutputListener listener;
    private static final Handler handler = new Handler(Looper.getMainLooper());
    private static final BlockingQueue<String> inputs = new LinkedBlockingQueue<>();

    public static void write(String text) {
        handler.post(() -> {
            if (listener != null) listener.onOutput(text);
        });
    }

    public static String readLine() {
        try {
            return inputs.take();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "";
        }
    }

    public static void sendInput(String text) {
        inputs.offer(text);
    }
}
