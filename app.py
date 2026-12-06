from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from functools import wraps
from datetime import date, datetime, timezone, timedelta
from io import BytesIO
from flask import send_file
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER


app = Flask(__name__)


# ==================================================
# KONFIGURASI
# ==================================================

app.secret_key = "si-ikd-secret-key"

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "si_ikd"
}

def get_db():
    return mysql.connector.connect(
        **DB_CONFIG,
        use_pure=True
    )


def init_db():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM petugas WHERE username = %s",
        ("petugas",)
    )

    petugas = cursor.fetchone()

    if petugas is None:
        cursor.execute("""
            INSERT INTO petugas
            (nama, username, password, unit, email)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            "Petugas",
            "petugas",
            "123456",
            "Pelayanan IKD",
            "petugas@siikd.local"
        ))

        conn.commit()

    cursor.close()
    conn.close()



def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):

        if "petugas_id" not in session:
            return redirect(url_for("login_petugas"))

        return f(*args, **kwargs)

    return decorated_function




@app.route("/petugas/pengaturan", methods=["GET", "POST"])
@login_required
def pengaturan_petugas():

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        petugas_id = session["petugas_id"]

        cursor.execute("""
            SELECT id, nama, username, unit, email
            FROM petugas
            WHERE id = %s
        """, (petugas_id,))

        petugas = cursor.fetchone()

        if not petugas:
            session.clear()
            return redirect(url_for("login_petugas"))


        cursor.execute("""
            SELECT *
            FROM pengaturan_pelayanan
            WHERE id = 1
        """)

        pengaturan = cursor.fetchone()

        if not pengaturan:
            cursor.execute("""INSERT INTO pengaturan_pelayanan (id, pelayanan_aktif, antrean_online, notifikasi_antrean) VALUES (1, 1, 1, 1)""")

            conn.commit()

            cursor.execute("""SELECT * FROM pengaturan_pelayanan WHERE id = 1""")

            pengaturan = cursor.fetchone()

        if request.method == "POST":

            form_type = request.form.get("form_type")


            if form_type == "profil":

                nama = request.form.get("nama", "").strip()
                username = request.form.get("username", "").strip()
                unit = request.form.get("unit", "").strip()
                email = request.form.get("email", "").strip()

                if not nama or not username or not unit or not email:
                    return render_template(
                        "pengaturan_petugas.html",
                        petugas=petugas,
                        pengaturan=pengaturan,
                        error="Semua informasi petugas wajib diisi."
                    )

                cursor.execute("""SELECT id FROM petugas WHERE username = %s AND id != %s""", (username, petugas_id))

                username_sudah_dipakai = cursor.fetchone()

                if username_sudah_dipakai:
                    return render_template("pengaturan_petugas.html",petugas=petugas,pengaturan=pengaturan,
                                            error="Username sudah digunakan petugas lain.")

                cursor.execute("""UPDATE petugas SET nama = %s,username = %s,unit = %s,email = %s WHERE id = %s""", 
                                (nama, username, unit, email, petugas_id))

                conn.commit()

                session["petugas_nama"] = nama
                session["petugas_username"] = username
                session["petugas_unit"] = unit

                return redirect(url_for("pengaturan_petugas"))



            elif form_type == "pelayanan":

                pelayanan_aktif = 1 if request.form.get("pelayanan_aktif") == "1" else 0

                antrean_online = 1 if request.form.get("antrean_online") == "1" else 0

                notifikasi_antrean = 1 if request.form.get("notifikasi_antrean") == "1" else 0

                cursor.execute("""UPDATE pengaturan_pelayanan SET pelayanan_aktif = %s,antrean_online = %s,notifikasi_antrean = %s WHERE id = 1""",
                                (pelayanan_aktif,antrean_online,notifikasi_antrean))

                conn.commit()

                return redirect(url_for("pengaturan_petugas"))

        return render_template("pengaturan_petugas.html",petugas=petugas,pengaturan=pengaturan)

    finally:
        cursor.close()
        conn.close()



@app.route("/")
def index():
    return render_template("index.html")



@app.route("/daftar", methods=["GET", "POST"])
def daftar():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT pelayanan_aktif, antrean_online
        FROM pengaturan_pelayanan
        WHERE id = 1
    """)

    pengaturan = cursor.fetchone()

    cursor.close()
    conn.close()

    if not pengaturan or not pengaturan["pelayanan_aktif"]:

        return render_template(
            "daftar.html",
            error="Mohon maaf, pelayanan IKD sedang tidak aktif."
        )

    if not pengaturan["antrean_online"]:

        return render_template(
            "daftar.html",
            error="Antrean online sedang dinonaktifkan. Silakan datang langsung ke kantor pelayanan."
        )

    if request.method == "POST":

        nik = request.form.get("nik", "").strip()
        nama = request.form.get("nama", "").strip()
        tanggal_lahir = request.form.get("tanggal_lahir", "").strip()
        email = request.form.get("email", "").strip()
        no_hp = request.form.get("no_hp", "").strip()
        jenis_permohonan = request.form.get(
            "jenis_permohonan", ""
        ).strip()


        if not nik or not nama or not tanggal_lahir or not email or not no_hp or not jenis_permohonan:

            return render_template(
                "daftar.html",
                error="Semua data wajib diisi."
            )

        if len(nik) != 16 or not nik.isdigit():

            return render_template(
                "daftar.html",
                error="NIK harus terdiri dari 16 digit angka."
            )
        
        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM pendaftar
            WHERE nik = %s
            AND status != 'Selesai'
        """, (nik,))

        existing = cursor.fetchone()

        if existing:

            cursor.close()
            conn.close()

            return render_template(
                "daftar.html",
                error="NIK tersebut masih memiliki antrean aktif."
            )


        now = datetime.now(timezone(timedelta(hours=7)))

        tanggal_daftar = now.strftime("%Y-%m-%d")
        waktu_daftar = now.strftime("%H:%M:%S")


        cursor.execute("""
            SELECT nomor_antrian
            FROM pendaftar
            ORDER BY id DESC
            LIMIT 1
        """)

        last_queue = cursor.fetchone()

        if last_queue:

            try:
                last_number = int(
                    last_queue["nomor_antrian"].split("-")[1]
                )

                next_number = last_number + 1

            except (ValueError, IndexError):
                next_number = 1

        else:
            next_number = 1

        nomor_antrian = f"IKD-{next_number:03d}"

        cursor.execute("""
            INSERT INTO pendaftar (nomor_antrian,nama,nik,tanggal_lahir,email,no_hp,jenis_permohonan,tanggal_daftar,
            waktu_daftar,status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""", (
            nomor_antrian,nama,nik,tanggal_lahir,email,no_hp,jenis_permohonan,tanggal_daftar,waktu_daftar,
            "Menunggu"
        ))

        conn.commit()

        cursor.close()
        conn.close()


        return render_template(
            "antrian.html",
            nama=nama,
            nomor_antrian=nomor_antrian,
            jenis_permohonan=jenis_permohonan,
            tanggal_daftar=tanggal_daftar,
            waktu_daftar=waktu_daftar
        )


    return render_template("daftar.html")



@app.route("/status", methods=["GET", "POST"])
def status():
    data = None
    error = None

    if request.method == "POST":
        keyword = request.form.get("keyword", "").strip()

        if not keyword:
            error = "Silakan masukkan NIK atau nomor antrean."

        else:
            conn = get_db()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("""
                SELECT
                    nama,
                    nik,
                    nomor_antrian,
                    jenis_permohonan,
                    status
                FROM pendaftar
                WHERE nik = %s OR nomor_antrian = %s
                LIMIT 1
            """, (keyword, keyword))

            data = cursor.fetchone()

            cursor.close()
            conn.close()

            if not data:
                error = "Data tidak ditemukan. Periksa kembali NIK atau nomor antrean."

    return render_template(
        "status.html",
        data=data,
        error=error
    )



@app.route("/petugas/login", methods=["GET", "POST"])
def login_petugas():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""SELECT * FROM petugas WHERE username = %s AND password = %s """, (
            username,password))

        petugas = cursor.fetchone()

        cursor.close()
        conn.close()


        if petugas:

            session["petugas_id"] = petugas["id"]
            session["petugas_nama"] = petugas["nama"]
            session["petugas_username"] = petugas["username"]

            return redirect(url_for("dashboard_petugas"))

        else:

            return render_template(
                "login_petugas.html",
                error="Username atau password salah."
            )


    return render_template("login_petugas.html")



@app.route("/petugas/logout")
def logout_petugas():

    session.clear()

    return redirect(url_for("login_petugas"))


@app.route("/petugas/dashboard")
@login_required
def dashboard_petugas():

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""SELECT COUNT(*) AS jumlah FROM pendaftar WHERE tanggal_daftar = %s """, (
        datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d"),))

    total = cursor.fetchone()["jumlah"]

    cursor.execute("""SELECT COUNT(*) AS jumlah FROM pendaftar WHERE status = 'Menunggu'""")

    menunggu = cursor.fetchone()["jumlah"]

    cursor.execute("""SELECT COUNT(*) AS jumlah FROM pendaftar WHERE status = 'Diproses'""")

    diproses = cursor.fetchone()["jumlah"]

    cursor.execute("""SELECT COUNT(*) AS jumlah FROM pendaftar WHERE status = 'Selesai'""")

    selesai = cursor.fetchone()["jumlah"]

    cursor.execute("""SELECT * FROM pendaftar ORDER BY id DESC LIMIT 5""")

    data_antrean = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("dashboard_petugas.html",total=total,menunggu=menunggu,diproses=diproses,selesai=selesai,
                            data_antrean=data_antrean)


@app.route("/petugas/antrean")
@login_required
def antrean_petugas():

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""SELECT * FROM pendaftar WHERE status = 'Menunggu' ORDER BY id ASC""")

    antrean_menunggu = cursor.fetchall()

    cursor.execute("""SELECT * FROM pendaftar WHERE status = 'Diproses' ORDER BY id ASC LIMIT 1""")

    antrean_diproses = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template("antrean_petugas.html",antrean_menunggu=antrean_menunggu,antrean_diproses=antrean_diproses)



@app.route("/petugas/antrean/panggil", methods=["POST"])
@login_required
def panggil_antrean():

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""SELECT * FROM pendaftar WHERE status = 'Menunggu' ORDER BY id ASC LIMIT 1 """)

    antrean = cursor.fetchone()

    if antrean:

        cursor.execute("""UPDATE pendaftar SET status = 'Diproses' WHERE id = %s""", 
                       (antrean["id"],))

        conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for("antrean_petugas"))



@app.route("/petugas/masyarakat")
@login_required
def detail_masyarakat():

    conn = get_db()
    cursor = conn.cursor(dictionary=True)


    cursor.execute("""
        SELECT *
        FROM pendaftar
        ORDER BY id DESC
    """)

    data_masyarakat = cursor.fetchall()


    cursor.close()
    conn.close()


    return render_template(
        "detail_masyarakat.html",
        data_masyarakat=data_masyarakat
    )



@app.route("/petugas/masyarakat/detail/<int:id>")
@login_required
def detail_data_masyarakat(id):

    conn = get_db()
    cursor = conn.cursor(dictionary=True)


    cursor.execute("""
        SELECT *
        FROM pendaftar
        WHERE id = %s
    """, (id,))

    data = cursor.fetchone()


    cursor.close()
    conn.close()


    if data is None:

        return redirect(
            url_for("detail_masyarakat")
        )


    return render_template(
        "detail_data_masyarakat.html",
        data=data
    )



@app.route(
    "/petugas/masyarakat/proses/<int:id>",
    methods=["POST"]
)
@login_required
def proses_pelayanan(id):

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM pendaftar
            WHERE id = %s
        """, (id,))

        data = cursor.fetchone()

        if not data:
            return redirect(url_for("detail_masyarakat"))

        if data["status"] == "Selesai":
            return redirect(
                url_for("detail_data_masyarakat", id=id)
            )

        now = datetime.now()
        tanggal = now.strftime("%Y-%m-%d")
        waktu = now.strftime("%H:%M:%S")

        cursor.execute("""
            SELECT id
            FROM riwayat_pelayanan
            WHERE pendaftar_id = %s
        """, (id,))

        riwayat_lama = cursor.fetchone()

        cursor.execute("""
            UPDATE pendaftar
            SET status = 'Selesai'
            WHERE id = %s
        """, (id,))

        if not riwayat_lama:
            cursor.execute("""
                INSERT INTO riwayat_pelayanan (
                    pendaftar_id,
                    nomor_antrian,
                    nama,
                    jenis_permohonan,
                    petugas,
                    tanggal,
                    waktu,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                data["id"],
                data["nomor_antrian"],
                data["nama"],
                data["jenis_permohonan"],
                session.get("petugas_nama", "Petugas"),
                tanggal,
                waktu,
                "Selesai"
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()

    return redirect(
        url_for("detail_data_masyarakat", id=id)
    )



# ==================================================
# RIWAYAT PELAYANAN
# ==================================================

@app.route("/petugas/riwayat")
@login_required
def riwayat_pelayanan():

    conn = get_db()
    cursor = conn.cursor(dictionary=True)


    cursor.execute("""SELECT * FROM riwayat_pelayanan ORDER BY id DESC""")

    riwayat = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("riwayat_pelayanan.html",riwayat=riwayat)


# ==================================================
# LAPORAN
# ==================================================


@app.route("/petugas/laporan")
@login_required
def laporan_pelayanan():

    tanggal_mulai = request.args.get("tanggal_mulai", "")
    tanggal_selesai = request.args.get("tanggal_selesai", "")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        kondisi = "WHERE status = 'Selesai'"
        params = []

        if tanggal_mulai:
            kondisi += " AND tanggal >= %s"
            params.append(tanggal_mulai)

        if tanggal_selesai:
            kondisi += " AND tanggal <= %s"
            params.append(tanggal_selesai)

        # TOTAL PELAYANAN SELESAI
        cursor.execute(f"""
            SELECT COUNT(*) AS jumlah
            FROM riwayat_pelayanan
            {kondisi}
        """, tuple(params))

        total = cursor.fetchone()["jumlah"]
        selesai = total

        # JUMLAH AKTIVASI BARU
        cursor.execute(f"""
            SELECT COUNT(*) AS jumlah
            FROM riwayat_pelayanan
            {kondisi}
            AND jenis_permohonan = %s
        """, tuple(params + ["Aktivasi Baru"]))

        aktivasi_baru = cursor.fetchone()["jumlah"]

        # JUMLAH AKTIVASI ULANG
        cursor.execute(f"""
            SELECT COUNT(*) AS jumlah
            FROM riwayat_pelayanan
            {kondisi}
            AND jenis_permohonan = %s
        """, tuple(params + ["Aktivasi Ulang"]))

        aktivasi_ulang = cursor.fetchone()["jumlah"]

        # REKAP BERDASARKAN TANGGAL
        cursor.execute(f"""
            SELECT
                tanggal,
                COUNT(*) AS total,
                SUM(
                    jenis_permohonan = 'Aktivasi Baru'
                ) AS aktivasi_baru,
                SUM(
                    jenis_permohonan = 'Aktivasi Ulang'
                ) AS aktivasi_ulang,
                SUM(status = 'Selesai') AS selesai
            FROM riwayat_pelayanan
            {kondisi}
            GROUP BY tanggal
            ORDER BY tanggal DESC
        """, tuple(params))

        rekap_harian = cursor.fetchall()

        # DATA GRAFIK
        grafik_harian = sorted(
            rekap_harian,
            key=lambda item: item["tanggal"] or date.min
        )

        # Ambil maksimal 7 hari terakhir
        grafik_harian = grafik_harian[-7:]

        for item in grafik_harian:
            item["tanggal_label"] = (
                item["tanggal"].strftime("%d %b")
                if item["tanggal"] else "-"
        )

        for item in grafik_harian:
            item["persentase"] = (
                round(item["total"] / max(
                    [x["total"] for x in grafik_harian] or [1]
                ) * 100)
            )

        # LABEL GRAFIK
        for item in rekap_harian:
            if item["tanggal"]:
                item["label"] = item["tanggal"].strftime("%d %b")
            else:
                item["label"] = "-"

        # REKAP JENIS PELAYANAN
        persentase_baru = (
            round(aktivasi_baru / total * 100)
            if total else 0
        )

        persentase_ulang = (
            round(aktivasi_ulang / total * 100)
            if total else 0
        )

    finally:
        cursor.close()
        conn.close()

    return render_template(
        "laporan_pelayanan.html",
        total=total,
        selesai=selesai,
        aktivasi_baru=aktivasi_baru,
        aktivasi_ulang=aktivasi_ulang,
        rekap_harian=rekap_harian,
        grafik_harian=grafik_harian,
        persentase_baru=persentase_baru,
        persentase_ulang=persentase_ulang,
        tanggal_mulai=tanggal_mulai,
        tanggal_selesai=tanggal_selesai
    )




@app.route("/petugas/laporan/export")
@login_required
def export_laporan():

    tanggal_mulai = request.args.get("tanggal_mulai", "")
    tanggal_selesai = request.args.get("tanggal_selesai", "")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        kondisi = "WHERE 1=1"
        params = []

        if tanggal_mulai:
            kondisi += " AND tanggal >= %s"
            params.append(tanggal_mulai)

        if tanggal_selesai:
            kondisi += " AND tanggal <= %s"
            params.append(tanggal_selesai)

        cursor.execute(f"""
            SELECT
                COUNT(*) AS total,
                SUM(status = 'Selesai') AS selesai,
                SUM(jenis_permohonan = 'Aktivasi Baru') AS aktivasi_baru,
                SUM(jenis_permohonan = 'Aktivasi Ulang') AS aktivasi_ulang
            FROM riwayat_pelayanan
            {kondisi}
        """, tuple(params))

        statistik = cursor.fetchone()

        cursor.execute(f"""
            SELECT
                tanggal,
                COUNT(*) AS total,
                SUM(jenis_permohonan = 'Aktivasi Baru') AS aktivasi_baru,
                SUM(jenis_permohonan = 'Aktivasi Ulang') AS aktivasi_ulang,
                SUM(status = 'Selesai') AS selesai
            FROM riwayat_pelayanan
            {kondisi}
            GROUP BY tanggal
            ORDER BY tanggal ASC
        """, tuple(params))

        data_harian = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=35,
        leftMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()

    judul = ParagraphStyle(
        "Judul",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=17,
        textColor=colors.HexColor("#315B50"),
        spaceAfter=8
    )

    isi = []

    isi.append(Paragraph("LAPORAN PELAYANAN IKD", judul))
    isi.append(Paragraph(
        "Rekapitulasi Pelayanan Identitas Kependudukan Digital",
        styles["Normal"]
    ))

    isi.append(Spacer(1, 18))

    periode = (
        f"{tanggal_mulai or 'Awal'} s/d "
        f"{tanggal_selesai or 'Sekarang'}"
    )

    isi.append(Paragraph(
        f"<b>Periode:</b> {periode}",
        styles["Normal"]
    ))

    isi.append(Spacer(1, 12))

    isi.append(Paragraph("<b>RINGKASAN PELAYANAN</b>", styles["Heading2"]))

    ringkasan = [
        ["Total Pelayanan", "Pelayanan Selesai",
         "Aktivasi Baru", "Aktivasi Ulang"],

        [
            statistik["total"] or 0,
            statistik["selesai"] or 0,
            statistik["aktivasi_baru"] or 0,
            statistik["aktivasi_ulang"] or 0
        ]
    ]

    tabel_ringkasan = Table(
        ringkasan,
        colWidths=[180, 180, 180, 180]
    )

    tabel_ringkasan.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#315B50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 10),
    ]))

    isi.append(tabel_ringkasan)
    isi.append(Spacer(1, 22))

    isi.append(Paragraph(
        "<b>REKAP PELAYANAN HARIAN</b>",
        styles["Heading2"]
    ))

    data_tabel = [[
        "Tanggal",
        "Total",
        "Aktivasi Baru",
        "Aktivasi Ulang",
        "Selesai"
    ]]

    for item in data_harian:
        tanggal = (
            item["tanggal"].strftime("%d-%m-%Y")
            if item["tanggal"] else "-"
        )

        data_tabel.append([
            tanggal,
            item["total"],
            item["aktivasi_baru"] or 0,
            item["aktivasi_ulang"] or 0,
            item["selesai"] or 0
        ])

    if not data_harian:
        data_tabel.append([
            "Belum ada data", "-", "-", "-", "-"
        ])

    tabel = Table(
        data_tabel,
        colWidths=[150, 100, 150, 150, 120],
        repeatRows=1
    )

    tabel.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#315B50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))

    isi.append(tabel)

    doc.build(isi)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Laporan_Pelayanan_IKD.pdf",
        mimetype="application/pdf"
    )


if __name__ == "__main__":

    init_db()

    app.run(debug=True)