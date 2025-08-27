import time
import requests
import config

# ================= Helper =================
def get_value(cells, col_id):
    col_id = int(col_id) if isinstance(col_id, str) else col_id
    for c in cells:
        if c.get("columnId") == col_id:
            return c.get("value", c.get("displayValue", ""))
    return ""

def get_sheet_rows():
    url = f"https://api.smartsheet.com/2.0/sheets/{config.SHEET_ID}"
    headers = {"Authorization": f"Bearer {config.SMARTSHEET_TOKEN}"}
    r = requests.get(url, headers=headers)
    if r.status_code == 200:
        return r.json().get("rows", [])
    else:
        print("⚠️ Gagal ambil data sheet:", r.text)
        return []

def update_cell(row_id, col_id, value):
    url = f"https://api.smartsheet.com/2.0/sheets/{config.SHEET_ID}/rows"
    headers = {
        "Authorization": f"Bearer {config.SMARTSHEET_TOKEN}",
        "Content-Type": "application/json"
    }
    body = [{
        "id": int(row_id),
        "cells": [{"columnId": int(col_id), "value": value}]
    }]
    r = requests.put(url, headers=headers, json=body)
    print("Update status:", r.status_code, r.text)


# ================= Telegram =================
def send_to_telegram(row):
    row_id = row["id"]
    cells = row["cells"]

    pengajuan = {
        "tanggal": get_value(cells, config.tanggal_col_id),
        "nama": get_value(cells, config.nama_col_id),
        "jabatan": get_value(cells, config.jabatan_col_id),
        "no_anggaran": get_value(cells, config.no_anggaran_col_id),
        "no_pengajuan": get_value(cells, config.no_pengajuan_col_id),
        "nilai": get_value(cells, config.nilai_col_id),
        "terbilang": get_value(cells, config.terbilang_col_id),
        "uraian": get_value(cells, config.uraian_col_id),
        "jenis_transfer": get_value(cells, config.jenis_transfer_col_id),
        "bank": get_value(cells, config.bank_col_id),
        "rekening": get_value(cells, config.rekening_col_id),
        "atas_nama": get_value(cells, config.atas_nama_col_id),
        "email_pemohon": get_value(cells, config.email_pemohon_col_id),
        "email_menyetujui": get_value(cells, config.email_menyetujui_col_id),
        "email_approver": get_value(cells, config.email_approver_col_id),
    }

    text = (
        f"📌 *Pengajuan Uang Baru*\n"
        f"Tanggal Pengajuan : {pengajuan['tanggal']}\n"
        f"Nama Pemohon      : {pengajuan['nama']}\n"
        f"Jabatan           : {pengajuan['jabatan']}\n"
        f"No. Anggaran      : {pengajuan['no_anggaran']}\n"
        f"No. Pengajuan     : {pengajuan['no_pengajuan']}\n"
        f"Nilai Diajukan    : {pengajuan['nilai']}\n"
        f"Jumlah Terbilang  : {pengajuan['terbilang']}\n"
        f"Uraian Pengajuan  : {pengajuan['uraian']}\n"
        f"Jenis Transfer    : {pengajuan['jenis_transfer']}\n"
        f"Nama Bank         : {pengajuan['bank']}\n"
        f"No Rekening       : {pengajuan['rekening']}\n"
        f"Atas Nama         : {pengajuan['atas_nama']}\n"
        f"Email Pemohon     : {pengajuan['email_pemohon']}\n"
        f"Email Menyetujui  : {pengajuan['email_menyetujui']}\n"
        f"Email Approver    : {pengajuan['email_approver']}"
    )

    payload = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
        "reply_markup": {
            "inline_keyboard": [
                [
                    {"text": "✅ Approve", "callback_data": f"approve:{row_id}"},
                    {"text": "❌ Decline", "callback_data": f"decline:{row_id}"}
                ]
            ]
        }
    }
    requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage", json=payload)
    update_cell(row_id, config.sent_col_id, "Yes")


# ================= Polling Telegram =================
def poll_telegram(last_update_id):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/getUpdates"
    params = {"offset": last_update_id + 1, "timeout": 5}
    r = requests.get(url, params=params)
    if r.status_code != 200:
        return last_update_id

    data = r.json()
    for update in data.get("result", []):
        last_update_id = update["update_id"]

        if "callback_query" in update:
            cq = update["callback_query"]
            action, row_id = cq["data"].split(":")
            chat_id = cq["message"]["chat"]["id"]

            if action == "approve":
                update_cell(row_id, config.status_col_id, "Approved")
                reply = "✅ Pengajuan berhasil di-*approve*."
            else:
                update_cell(row_id, config.status_col_id, "Declined")
                reply = "❌ Pengajuan berhasil di-*decline*."

            requests.post(
                f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage",
                json={"chat_id": chat_id, "text": reply, "parse_mode": "Markdown"}
            )

    return last_update_id


# ================= Main Loop =================
def main():
    seen_pengajuan = set()
    last_update_id = 0
    print("🚀 Bot polling dimulai...")

    while True:
        # Poll Smartsheet
        rows = get_sheet_rows()
        for row in rows:
            cells = row["cells"]
            no_pengajuan = get_value(cells, config.no_pengajuan_col_id)
            status = get_value(cells, config.status_col_id)
            sent = get_value(cells, config.sent_col_id)

            if no_pengajuan and status == "Assigned" and sent != "Yes" and no_pengajuan not in seen_pengajuan:
                send_to_telegram(row)
                seen_pengajuan.add(no_pengajuan)

        # Poll Telegram
        last_update_id = poll_telegram(last_update_id)

        time.sleep(3)


if __name__ == "__main__":
    main()
