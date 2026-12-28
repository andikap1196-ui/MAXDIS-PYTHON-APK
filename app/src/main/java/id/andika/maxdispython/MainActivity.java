package id.andika.maxdispython;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.content.pm.PackageManager;
import android.Manifest;
import android.widget.*;
import android.graphics.Color;
import android.graphics.Typeface;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

public class MainActivity extends Activity {
    TextView console;
    EditText command;
    ScrollView scroll;
    Button send;
    boolean started = false;

    void append(String text) {
        console.append(text);
        scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
    }

    void startPython() {
        if (started) return;
        started = true;
        send.setEnabled(true);
        append("\n[ MENJALANKAN MAXDIS PYTHON ASLI ]\n\n");

        new Thread(() -> {
            try {
                if (!Python.isStarted()) {
                    Python.start(new AndroidPlatform(this));
                }
                Python.getInstance().getModule("terminal").callAttr("run");
                TerminalIO.write("\n[ PROGRAM SELESAI ]\n");
            } catch (Throwable e) {
                TerminalIO.write("\n[ ERROR ] " + e.toString() + "\n");
            }
        }).start();
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.BLACK);
        root.setPadding(10, 10, 10, 10);

        TextView title = new TextView(this);
        title.setText("MAXDIS PYTHON - TERMINAL ASLI");
        title.setTextColor(Color.GREEN);
        title.setTextSize(17);
        title.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        title.setPadding(5, 10, 5, 15);
        root.addView(title);

        scroll = new ScrollView(this);
        console = new TextView(this);
        console.setTextColor(Color.GREEN);
        console.setTextSize(13);
        console.setTypeface(Typeface.MONOSPACE);
        console.setTextIsSelectable(true);
        scroll.addView(console);
        root.addView(scroll, new LinearLayout.LayoutParams(
            -1, 0, 1
        ));

        LinearLayout bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.HORIZONTAL);

        command = new EditText(this);
        command.setSingleLine(true);
        command.setTextColor(Color.WHITE);
        command.setHintTextColor(Color.GRAY);
        command.setHint("Ketik pilihan / jawaban...");
        command.setTextSize(14);
        command.setImeOptions(EditorInfo.IME_ACTION_SEND);
        bottom.addView(command, new LinearLayout.LayoutParams(0, -2, 1));

        send = new Button(this);
        send.setText("KIRIM");
        send.setEnabled(false);
        bottom.addView(send);
        root.addView(bottom);

        setContentView(root);
        TerminalIO.setAppFilesDir(getFilesDir().getAbsolutePath());

        TerminalIO.listener = text -> append(text);

        send.setOnClickListener(v -> submit());
        command.setOnEditorActionListener((v, action, event) -> {
            submit();
            return true;
        });

        if (checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{
                Manifest.permission.READ_EXTERNAL_STORAGE,
                Manifest.permission.WRITE_EXTERNAL_STORAGE
            }, 100);
        } else {
            startPython();
        }
    }

    void submit() {
        String value = command.getText().toString();
        if (value.isEmpty()) return;
        append(value + "\n");
        TerminalIO.sendInput(value);
        command.setText("");
    }

    @Override
    public void onRequestPermissionsResult(int requestCode,
            String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode == 100) {
            startPython();
        }
    }
}
