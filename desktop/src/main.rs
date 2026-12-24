//! A window for the app in ../app, the same files as on the web. The page may use the three
//! commands below and nothing else of the computer (there is no capabilities folder), and
//! its own rules (app/index.html) forbid every connection.
#![windows_subsystem = "windows"]

use std::{
    fs,
    io::{self, Write},
    path::PathBuf,
};
use tauri::{AppHandle, Manager, WebviewUrl, WebviewWindowBuilder, webview::NewWindowResponse};

// Every event a second time, one on each line (app/js/db.js). Where the computer cannot do it, the page hears of it.

fn place(app: &AppHandle, name: &str) -> io::Result<PathBuf> {
    let folder = app.path().app_local_data_dir().map_err(io::Error::other)?;
    fs::create_dir_all(&folder)?;
    Ok(folder.join(name))
}

/// Returns when the text is on the disk, not before.
fn write(mut file: fs::File, text: &str) -> io::Result<()> {
    file.write_all(text.as_bytes())?;
    file.sync_all()
}

#[tauri::command]
fn read(app: AppHandle) -> Result<String, String> {
    match place(&app, "records.jsonl").and_then(fs::read) {
        Ok(bytes) => Ok(String::from_utf8_lossy(&bytes).into_owned()),
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(String::new()),
        Err(e) => Err(e.to_string()),
    }
}

#[tauri::command]
fn append(app: AppHandle, text: &str) -> Result<(), String> {
    place(&app, "records.jsonl")
        .and_then(|path| fs::File::options().create(true).append(true).open(path))
        .and_then(|file| write(file, text))
        .map_err(|e| e.to_string())
}

#[tauri::command]
fn replace(app: AppHandle, text: &str) -> Result<(), String> {
    (|| {
        let fresh = place(&app, "records.new")?;
        write(fs::File::create(&fresh)?, text)?;
        fs::rename(fresh, place(&app, "records.jsonl")?)
    })()
    .map_err(|e: io::Error| e.to_string())
}

fn main() {
    tauri::Builder::default()
        // Two programs would write the same records without seeing each other. The second one only shows the window of the first.
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .invoke_handler(tauri::generate_handler![read, append, replace])
        .setup(|app| {
            WebviewWindowBuilder::new(app, "main", WebviewUrl::default())
                .title("Site Tally")
                .inner_size(1100.0, 800.0)
                .min_inner_size(340.0, 480.0)
                .use_https_scheme(true) // part of the address the records belong to on Windows: it must never change
                .enable_clipboard_access()
                .on_navigation(|url| url.scheme() == "tauri" || url.host_str() == Some("tauri.localhost"))
                // Links to anywhere else open in the browser.
                .on_new_window(|url, _| {
                    if url.scheme() == "https" {
                        let _ = open::that_detached(url.as_str());
                    }
                    NewWindowResponse::Deny
                })
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("the window could not be opened");
}
