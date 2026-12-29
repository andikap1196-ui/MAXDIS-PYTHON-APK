package id.andika.maxdispython;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.Manifest;
import android.widget.*;
import android.graphics.Color;
import android.graphics.Typeface;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Calendar;
import java.util.Locale;

public class MainActivity extends Activity {
    TextView console;
    EditText command;
    ScrollView scroll;
    Button send;
    boolean started = false;
    boolean unlocked = false;
    LinearLayout notesList;
    EditText searchBox;
    SharedPreferences prefs;

    int dark = Color.rgb(35, 38, 43);
    int red = Color.rgb(230, 65, 65);
    int paper = Color.rgb(250, 249, 246);

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("noted_data", MODE_PRIVATE);
        showNoted();
    }

    JSONArray getNotes() {
        try {
            return new JSONArray(prefs.getString("notes", "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    void saveNotes(JSONArray data) {
        prefs.edit().putString("notes", data.toString()).apply();
    }

    void showNoted() {
        unlocked = false;

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(paper);
        root.setPadding(20, 25, 20, 12);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout heading = new LinearLayout(this);
        heading.setOrientation(LinearLayout.VERTICAL);

        TextView title = new TextView(this);
        title.setText("Noted");
        title.setTextColor(dark);
        title.setTextSize(30);
        title.setTypeface(null, Typeface.BOLD);
        heading.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText("Catatan harian");
        subtitle.setTextColor(Color.GRAY);
        subtitle.setTextSize(13);
        heading.addView(subtitle);

        header.addView(heading, new LinearLayout.LayoutParams(0, -2, 1));

        TextView add = new TextView(this);
        add.setText("+");
        add.setTextColor(Color.WHITE);
        add.setTextSize(30);
        add.setGravity(Gravity.CENTER);
        add.setBackgroundColor(red);
        header.addView(add, new LinearLayout.LayoutParams(52, 52));
        add.setOnClickListener(v -> editNote(-1));

        root.addView(header);

        searchBox = new EditText(this);
        searchBox.setSingleLine(true);
        searchBox.setTextSize(15);
        searchBox.setTextColor(dark);
        searchBox.setHintTextColor(Color.GRAY);
        searchBox.setHint("Cari catatan atau masukkan kode akses");
        searchBox.setPadding(15, 10, 15, 10);
        searchBox.setBackgroundColor(Color.WHITE);
        searchBox.setImeOptions(EditorInfo.IME_ACTION_DONE);

        LinearLayout.LayoutParams searchParams =
            new LinearLayout.LayoutParams(-1, -2);
        searchParams.setMargins(0, 22, 0, 15);
        root.addView(searchBox, searchParams);

        scroll = new ScrollView(this);
        notesList = new LinearLayout(this);
        notesList.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(notesList);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        TextView footer = new TextView(this);
        footer.setText("Catatan tersimpan di perangkat");
        footer.setTextColor(Color.GRAY);
        footer.setTextSize(11);
        footer.setGravity(Gravity.CENTER);
        footer.setPadding(0, 12, 0, 5);
        root.addView(footer);

        setContentView(root);
        refreshNotes("");

        searchBox.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int st, int c, int a) {}
            public void onTextChanged(CharSequence s, int st, int before, int count) {
                int day = Calendar.getInstance().get(Calendar.DAY_OF_MONTH);
                String code = String.format(Locale.US, "18:%02d", day);

                if (!unlocked && s.toString().trim().equals(code)) {
                    unlocked = true;
                    openMaxdis();
                } else {
                    refreshNotes(s.toString());
                }
            }
            public void afterTextChanged(Editable e) {}
        });
    }

    void refreshNotes(String filter) {
        if (notesList == null) return;
        notesList.removeAllViews();

        JSONArray data = getNotes();
        int shown = 0;

        for (int i = 0; i < data.length(); i++) {
            JSONObject item = data.optJSONObject(i);
            if (item == null) continue;

            String name = item.optString("title", "Tanpa judul");
            String body = item.optString("body", "");

            if (!(name + " " + body).toLowerCase()
                    .contains(filter.toLowerCase())) continue;

            final int index = i;

            LinearLayout card = new LinearLayout(this);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setPadding(16, 14, 16, 14);
            card.setBackgroundColor(Color.WHITE);

            TextView noteTitle = new TextView(this);
            noteTitle.setText(name.isEmpty() ? "Tanpa judul" : name);
            noteTitle.setTextColor(dark);
            noteTitle.setTextSize(17);
            noteTitle.setTypeface(null, Typeface.BOLD);
            card.addView(noteTitle);

            TextView noteBody = new TextView(this);
            noteBody.setText(body);
            noteBody.setTextColor(Color.DKGRAY);
            noteBody.setTextSize(14);
            noteBody.setMaxLines(4);
            noteBody.setPadding(0, 7, 0, 0);
            card.addView(noteBody);

            LinearLayout.LayoutParams cp =
                new LinearLayout.LayoutParams(-1, -2);
            cp.setMargins(0, 0, 0, 12);
            notesList.addView(card, cp);

            card.setOnClickListener(v -> editNote(index));
            card.setOnLongClickListener(v -> {
                new AlertDialog.Builder(this)
                    .setTitle("Hapus catatan?")
                    .setMessage(name)
                    .setNegativeButton("Batal", null)
                    .setPositiveButton("Hapus", (d, w) -> deleteNote(index))
                    .show();
                return true;
            });
            shown++;
        }

        if (shown == 0) {
            TextView empty = new TextView(this);
            empty.setText(filter.isEmpty()
                ? "Belum ada catatan.\nTekan + untuk membuat catatan baru."
                : "Catatan tidak ditemukan.");
            empty.setTextColor(Color.GRAY);
            empty.setTextSize(15);
            empty.setGravity(Gravity.CENTER);
            empty.setPadding(15, 55, 15, 30);
            notesList.addView(empty);
        }
    }

    void editNote(int index) {
        JSONArray data = getNotes();
        JSONObject old = index >= 0 ? data.optJSONObject(index) : null;

        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(18, 8, 18, 5);

        EditText noteTitle = new EditText(this);
        noteTitle.setSingleLine(true);
        noteTitle.setHint("Judul catatan");
        noteTitle.setText(old == null ? "" : old.optString("title"));
        form.addView(noteTitle);

        EditText noteBody = new EditText(this);
        noteBody.setGravity(Gravity.TOP);
        noteBody.setMinLines(7);
        noteBody.setHint("Tulis catatan di sini...");
        noteBody.setText(old == null ? "" : old.optString("body"));
        form.addView(noteBody);

        AlertDialog dialog = new AlertDialog.Builder(this)
            .setTitle(index < 0 ? "Catatan baru" : "Edit catatan")
            .setView(form)
            .setNegativeButton("Batal", null)
            .setPositiveButton("Simpan", null)
            .create();

        dialog.setOnShowListener(d -> dialog.getButton(-1).setOnClickListener(v -> {
            String name = noteTitle.getText().toString().trim();
            String body = noteBody.getText().toString().trim();

            if (name.isEmpty() && body.isEmpty()) {
                Toast.makeText(this, "Catatan masih kosong", Toast.LENGTH_SHORT).show();
                return;
            }

            JSONObject item = new JSONObject();
            try {
                item.put("title", name);
                item.put("body", body);
                if (index < 0) data.put(item);
                else data.put(index, item);
                saveNotes(data);
            } catch (Exception e) {
                Toast.makeText(this, "Gagal menyimpan", Toast.LENGTH_SHORT).show();
                return;
            }

            dialog.dismiss();
            refreshNotes(searchBox == null ? "" : searchBox.getText().toString());
        }));

        dialog.show();
    }

    void deleteNote(int index) {
        JSONArray old = getNotes();
        JSONArray updated = new JSONArray();
        for (int i = 0; i < old.length(); i++) {
            if (i != index) updated.put(old.optJSONObject(i));
        }
        saveNotes(updated);
        refreshNotes(searchBox == null ? "" : searchBox.getText().toString());
        Toast.makeText(this, "Catatan dihapus", Toast.LENGTH_SHORT).show();
    }

    void openMaxdis() {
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
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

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
        TerminalIO.listener = text -> runOnUiThread(() -> append(text));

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

    void append(String text) {
        if (console == null || scroll == null) return;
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
            } finally {
                runOnUiThread(() -> {
                    started = false;
                    unlocked = false;
                    showNoted();
                });
            }
        }).start();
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
