package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.Spinner;

public class HomeActivity extends Activity {
    private DataManager dm;
    private String selectedSpread = "单张";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_home);
        dm = DataManager.get(this);

        // Populate spinner
        String[] names = new String[dm.spreads.size()];
        for (int i = 0; i < dm.spreads.size(); i++) names[i] = dm.spreads.get(i).name;
        Spinner spinner = findViewById(R.id.spinner);
        spinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, names));
        spinner.setSelection(0);
        spinner.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener() {
            public void onItemSelected(android.widget.AdapterView<?> p, View v, int pos, long id) {
                selectedSpread = names[pos];
            }
            public void onNothingSelected(android.widget.AdapterView<?> p) {}
        });

        findViewById(R.id.drawBtn).setOnClickListener(v -> {
            EditText q = findViewById(R.id.questionInput);
            String question = q.getText().toString().trim();
            if (question.isEmpty()) {
                q.setError("请先写下你的问题");
                return;
            }
            Intent i = new Intent(this, DrawActivity.class);
            i.putExtra("question", question);
            i.putExtra("spread", selectedSpread);
            startActivity(i);
        });

        findViewById(R.id.spreadsBtn).setOnClickListener(v ->
            startActivity(new Intent(this, SpreadsActivity.class)));
        findViewById(R.id.archiveBtn).setOnClickListener(v ->
            startActivity(new Intent(this, ArchiveActivity.class)));
        findViewById(R.id.settingsBtn).setOnClickListener(v ->
            startActivity(new Intent(this, SettingsActivity.class)));
    }
}
