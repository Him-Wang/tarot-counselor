package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.Toast;

public class SettingsActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_settings);
        dm = DataManager.get(this);

        EditText keyInput = findViewById(R.id.apiKeyInput);
        EditText endpointInput = findViewById(R.id.endpointInput);
        keyInput.setText(dm.getApiKey());
        endpointInput.setText(dm.getEndpoint());

        findViewById(R.id.saveBtn).setOnClickListener(v -> {
            dm.setApiKey(keyInput.getText().toString().trim());
            dm.setEndpoint(endpointInput.getText().toString().trim());
            Toast.makeText(this, "已保存", Toast.LENGTH_SHORT).show();
            finish();
        });

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }
}
