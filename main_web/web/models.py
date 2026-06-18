from django.conf import settings
from django.db import models


class ImplementationLog(models.Model):
    STATUS_CHOICES = [("proses","Proses"),("selesai","Selesai"),("pending","Pending")]
    HASIL_CHOICES  = [("berhasil","Berhasil"),("gagal","Gagal")]

    project_id         = models.CharField(max_length=100, default="", blank=True, db_index=True)
    tanggal            = models.DateField(null=True, blank=True)
    aktivitas          = models.CharField(max_length=200, default="")
    penanggung_jawab   = models.CharField(max_length=200, default="")
    status             = models.CharField(max_length=50, choices=STATUS_CHOICES, default="proses")
    versi              = models.CharField(max_length=100, default="v1.0")
    hasil              = models.CharField(max_length=50, choices=HASIL_CHOICES, default="berhasil")
    catatan            = models.TextField(blank=True, default="")
    gambar             = models.FileField(upload_to="implementation_logs/", null=True, blank=True)
    lokasi_deployment  = models.CharField(max_length=200, default="")
    nama_sistem        = models.CharField(max_length=200, default="")
    created_at         = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.aktivitas} - {self.tanggal}"


class LogImage(models.Model):
    log         = models.ForeignKey(ImplementationLog, on_delete=models.CASCADE, related_name="images")
    gambar      = models.FileField(upload_to="implementation_logs/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Gambar untuk log #{self.log_id}"


class UserProfile(models.Model):
    user            = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    profile_picture = models.FileField(upload_to="profile_pics/", null=True, blank=True)

    def __str__(self):
        return f"Profil {self.user.username}"


class EnvironmentRecord(models.Model):
    project_id    = models.CharField(max_length=100, default="", blank=True, db_index=True)
    timestamp     = models.DateTimeField(auto_now_add=True)
    cpu_usage     = models.FloatField(default=0.0)
    disk_usage    = models.FloatField(default=0.0)
    memory_usage  = models.FloatField(default=0.0)
    response_time = models.IntegerField(default=0)
    uptime        = models.CharField(max_length=100, default="")

    def __str__(self):
        return f"Environment {self.timestamp:%Y-%m-%d %H:%M:%S}"


class ModelTransaction(models.Model):
    project_id           = models.CharField(max_length=100, default="", blank=True, db_index=True)
    timestamp            = models.DateTimeField(auto_now_add=True)
    model_id             = models.CharField(max_length=100, default="")
    input_features       = models.TextField(blank=True, default="")
    output_label         = models.CharField(max_length=200, default="")
    confidence           = models.FloatField(null=True, blank=True)
    data_input_model     = models.JSONField(blank=True, default=list)
    ground_truth         = models.CharField(max_length=200, blank=True, default="")
    id_log_transaksi     = models.CharField(max_length=100, default="")
    id_sistem            = models.CharField(max_length=100, default="")
    id_transaksi         = models.CharField(max_length=100, default="")
    konteks_permintaan   = models.TextField(blank=True, default="")
    label_output         = models.CharField(max_length=200, default="")
    prediksi_model       = models.CharField(max_length=200, default="")
    probabilitas_skor    = models.FloatField(null=True, blank=True)
    sumber_data          = models.CharField(max_length=200, default="")
    timestamp_transaksi  = models.DateTimeField(null=True, blank=True)
    tipe_data_input      = models.CharField(max_length=100, default="")
    waktu_inferensi_ms   = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return self.id_transaksi or f"Transaksi model #{self.pk}"


class MaintenanceNote(models.Model):
    STATUS_CHOICES = [
        ("scheduled","Scheduled"),
        ("on_progress","On Progress"),
        ("completed","Completed"),
    ]

    project_id = models.CharField(max_length=100, default="", blank=True, db_index=True)
    judul      = models.CharField(max_length=200)
    deskripsi  = models.TextField()
    staff      = models.CharField(max_length=200, default="", blank=True)
    status     = models.CharField(max_length=50, choices=STATUS_CHOICES, default="scheduled")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.judul


class MaintenanceAttachment(models.Model):
    note        = models.ForeignKey(MaintenanceNote, on_delete=models.CASCADE, related_name="attachments")
    file        = models.FileField(upload_to="maintenance_notes/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Lampiran maintenance #{self.note_id}"


class PerformanceRecord(models.Model):
    STATUS_CHOICES = [
        ("baik","Baik"),
        ("perlu_perhatian","Perlu Perhatian"),
        ("kritis","Kritis"),
    ]

    project_id       = models.CharField(max_length=100, default="", blank=True, db_index=True)
    nama_sistem      = models.CharField(max_length=200)
    tanggal_evaluasi = models.DateField(null=True, blank=True)
    akurasi          = models.FloatField(null=True, blank=True)
    presisi          = models.FloatField(null=True, blank=True)
    recall           = models.FloatField(null=True, blank=True)
    f1_score         = models.FloatField(null=True, blank=True)
    latency_ms       = models.IntegerField(null=True, blank=True)
    throughput       = models.FloatField(null=True, blank=True)
    error_rate       = models.FloatField(null=True, blank=True)
    status_sistem    = models.CharField(max_length=50, choices=STATUS_CHOICES, default="baik")
    catatan          = models.TextField(blank=True, default="")
    created_at       = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nama_sistem} - {self.tanggal_evaluasi}"
