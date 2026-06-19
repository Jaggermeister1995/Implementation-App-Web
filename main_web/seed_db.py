import os
import sys
import django
from datetime import date, timedelta, datetime
from django.utils import timezone
import random

# Configure Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'implementation_web.settings')
django.setup()

from web.models import (
    ImplementationLog, LogImage, EnvironmentRecord,
    ModelTransaction, MaintenanceNote, PerformanceRecord
)

PROJECTS = ['TIF-2', 'PRJ-2024-001', 'PRJ-2025-002']

def clean_database():
    print("Clearing old records for projects:", PROJECTS)
    for model in [ImplementationLog, EnvironmentRecord, ModelTransaction, MaintenanceNote, PerformanceRecord]:
        count, _ = model.objects.filter(project_id__in=PROJECTS).delete()
        print(f"  Deleted {count} records from {model.__name__}")
    
    # Also clean blank project_ids just in case
    count, _ = ImplementationLog.objects.filter(project_id='').delete()
    print(f"  Deleted {count} blank project_id records from ImplementationLog")


def seed_tif2():
    pid = 'TIF-2'
    print(f"\nSeeding project: {pid} (Sitem Cerdas Dummy TIF-2)")
    
    # 1. ImplementationLog
    logs = [
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 5, 22),
            aktivitas="Analisis Kebutuhan Klasifikasi Gambar Medis",
            penanggung_jawab="Prof. Joko Susilo",
            status="selesai",
            versi="v0.1",
            hasil="berhasil",
            catatan="Pengumpulan 10.000 dataset gambar X-Ray dada dari RS Mitra. Pelabelan selesai.",
            lokasi_deployment="Lab Penelitian Lt.2",
            nama_sistem="Sistem Medis-AI"
        ),
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 6, 5),
            aktivitas="Training Awal Model ResNet50",
            penanggung_jawab="Dr. Eko Wahyudi",
            status="selesai",
            versi="v0.5",
            hasil="berhasil",
            catatan="Model dilatih selama 50 epoch. Akurasi mencapai 89.4%.",
            lokasi_deployment="Cluster GPU Lab-3",
            nama_sistem="Sistem Medis-AI"
        ),
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 6, 12),
            aktivitas="Fine-tuning Hyperparameters & Data Augmentation",
            penanggung_jawab="Dr. Eko Wahyudi",
            status="selesai",
            versi="v0.8",
            hasil="berhasil",
            catatan="Menerapkan augmentasi rotasi dan zoom. Akurasi meningkat ke 92.5%.",
            lokasi_deployment="Cluster GPU Lab-3",
            nama_sistem="Sistem Medis-AI"
        ),
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 6, 19),
            aktivitas="Integrasi Backend API & Uji Coba Deployment",
            penanggung_jawab="Rian Hidayat, S.Kom",
            status="proses",
            versi="v1.0-rc1",
            hasil="berhasil",
            catatan="API RESTful terintegrasi dengan SIMRS rumah sakit. Menunggu feedback dokter.",
            lokasi_deployment="Server Internal RS Mitra",
            nama_sistem="Sistem Medis-AI"
        )
    ]
    ImplementationLog.objects.bulk_create(logs)
    print(f"  Created {len(logs)} ImplementationLog records")

    # 2. EnvironmentRecord
    now = timezone.now()
    envs = []
    for i in range(10):
        ts = now - timedelta(hours=i * 2)
        envs.append(EnvironmentRecord(
            project_id=pid,
            timestamp=ts,
            cpu_usage=round(random.uniform(40.0, 75.0), 1),
            memory_usage=round(random.uniform(55.0, 80.0), 1),
            disk_usage=45.2,
            response_time=random.randint(90, 160),
            uptime=f"{24 + i} jam"
        ))
    EnvironmentRecord.objects.bulk_create(envs)
    print(f"  Created {len(envs)} EnvironmentRecord records")

    # 3. PerformanceRecord
    perfs = [
        PerformanceRecord(
            project_id=pid, nama_sistem="Sistem Medis-AI",
            tanggal_evaluasi=date(2026, 6, 5), akurasi=0.894, presisi=0.885, recall=0.890, f1_score=0.887,
            latency_ms=150, throughput=12.5, error_rate=10.6, status_sistem="baik",
            catatan="Evaluasi epoch 50 pada test set awal."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="Sistem Medis-AI",
            tanggal_evaluasi=date(2026, 6, 12), akurasi=0.925, presisi=0.918, recall=0.922, f1_score=0.920,
            latency_ms=135, throughput=15.0, error_rate=7.5, status_sistem="baik",
            catatan="Peningkatan setelah fine-tuning & augmentasi data."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="Sistem Medis-AI",
            tanggal_evaluasi=date(2026, 6, 19), akurasi=0.931, presisi=0.928, recall=0.930, f1_score=0.929,
            latency_ms=120, throughput=18.2, error_rate=6.9, status_sistem="baik",
            catatan="Hasil uji coba real-world data sandbox RS Mitra."
        )
    ]
    PerformanceRecord.objects.bulk_create(perfs)
    print(f"  Created {len(perfs)} PerformanceRecord records")

    # 4. ModelTransaction
    trans = []
    inputs = [
        ('image/png', 'Normal', 0.98),
        ('image/jpeg', 'Pneumonia', 0.94),
        ('image/jpeg', 'Normal', 0.91),
        ('image/png', 'COVID-19', 0.88),
        ('image/png', 'Normal', 0.97),
        ('image/jpeg', 'Pneumonia', 0.95),
        ('image/jpeg', 'Normal', 0.96),
        ('image/png', 'COVID-19', 0.92)
    ]
    for i, (tipe, pred, conf) in enumerate(inputs):
        ts = now - timedelta(minutes=i * 15)
        trans.append(ModelTransaction(
            project_id=pid,
            timestamp=ts,
            timestamp_transaksi=ts,
            model_id="resnet50-xray-v1",
            id_transaksi=f"TX-TIF2-{1000 + i}",
            id_sistem="Sistem Medis-AI",
            tipe_data_input=tipe,
            prediksi_model=pred,
            label_output=pred,
            probabilitas_skor=conf,
            ground_truth=pred if random.random() > 0.1 else "Normal",
            sumber_data="API SIMRS",
            waktu_inferensi_ms=random.randint(110, 160),
            konteks_permintaan="Diagnosa Mandiri"
        ))
    ModelTransaction.objects.bulk_create(trans)
    print(f"  Created {len(trans)} ModelTransaction records")

    # 5. MaintenanceNote
    notes = [
        MaintenanceNote(
            project_id=pid,
            judul="Backup Database & Dataset",
            deskripsi="Melakukan backup data gambar raw dan anotasi ke server NAS sekunder.",
            staff="Rian Hidayat, S.Kom", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Upgrade Driver CUDA & GPU",
            deskripsi="Update CUDA toolkit ke versi 12.1 untuk optimasi training speed ResNet.",
            staff="Dr. Eko Wahyudi", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Pembersihan Cache Hasil Inference",
            deskripsi="Menghapus cache gambar lama di direktori temp untuk membebaskan ruang disk.",
            staff="Rian Hidayat, S.Kom", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Pembaruan Sertifikat SSL Server API",
            deskripsi="Sertifikat Let's Encrypt akan kedaluwarsa. Jadwalkan renewal otomatis.",
            staff="Rian Hidayat, S.Kom", status="scheduled"
        )
    ]
    MaintenanceNote.objects.bulk_create(notes)
    print(f"  Created {len(notes)} MaintenanceNote records")


def seed_prj2024001():
    pid = 'PRJ-2024-001'
    print(f"\nSeeding project: {pid} (Sistem Deteksi Anomali Transaksi)")

    # 1. ImplementationLog
    logs = [
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 5, 11),
            aktivitas="Analisis Fraud Pattern & Requirement Gathering",
            penanggung_jawab="Razan Al Jibran",
            status="selesai",
            versi="v0.1",
            hasil="berhasil",
            catatan="Menganalisis historical data transaksi mencurigakan tahun 2025. SRS disetujui.",
            lokasi_deployment="Office Server",
            nama_sistem="Fraud-Detection System"
        ),
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 5, 15),
            aktivitas="Pembuatan Pipeline Data Streaming Kafka",
            penanggung_jawab="Dimas Priyono",
            status="selesai",
            versi="v0.3",
            hasil="berhasil",
            catatan="Berhasil setup Kafka broker untuk stream transaksi real-time dengan latency < 5ms.",
            lokasi_deployment="Staging Cloud VM",
            nama_sistem="Fraud-Detection System"
        ),
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 5, 21),
            aktivitas="Training & Validasi Model Isolation Forest",
            penanggung_jawab="Jane Doe",
            status="selesai",
            versi="v0.8",
            hasil="berhasil",
            catatan="Melatih model Isolation Forest pada dataset transaksi retail. F1-Score 95.2%.",
            lokasi_deployment="GPU Rack-02",
            nama_sistem="Fraud-Detection System"
        ),
        ImplementationLog(
            project_id=pid,
            tanggal=date(2026, 5, 22),
            aktivitas="Deployment Model ke Cluster Kubernetes Production",
            penanggung_jawab="Razan Al Jibran",
            status="selesai",
            versi="v1.0",
            hasil="berhasil",
            catatan="Model dideploy menggunakan Helm chart di cluster Kubernetes GKE. Integrasi Core Banking lancar.",
            lokasi_deployment="GCP Kubernetes GKE",
            nama_sistem="Fraud-Detection System"
        )
    ]
    ImplementationLog.objects.bulk_create(logs)
    print(f"  Created {len(logs)} ImplementationLog records")

    # 2. EnvironmentRecord
    now = timezone.now()
    envs = []
    for i in range(10):
        ts = now - timedelta(hours=i * 3)
        envs.append(EnvironmentRecord(
            project_id=pid,
            timestamp=ts,
            cpu_usage=round(random.uniform(20.0, 50.0), 1),
            memory_usage=round(random.uniform(40.0, 65.0), 1),
            disk_usage=31.8,
            response_time=random.randint(12, 28),
            uptime=f"{48 + i * 2} jam"
        ))
    EnvironmentRecord.objects.bulk_create(envs)
    print(f"  Created {len(envs)} EnvironmentRecord records")

    # 3. PerformanceRecord
    perfs = [
        PerformanceRecord(
            project_id=pid, nama_sistem="Fraud-Detection System",
            tanggal_evaluasi=date(2026, 5, 21), akurasi=0.954, presisi=0.942, recall=0.950, f1_score=0.946,
            latency_ms=25, throughput=180.5, error_rate=4.6, status_sistem="baik",
            catatan="Hasil evaluasi test set offline."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="Fraud-Detection System",
            tanggal_evaluasi=date(2026, 5, 28), akurasi=0.968, presisi=0.959, recall=0.965, f1_score=0.962,
            latency_ms=20, throughput=220.0, error_rate=3.2, status_sistem="baik",
            catatan="Evaluasi minggu pertama pasca-production deployment."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="Fraud-Detection System",
            tanggal_evaluasi=date(2026, 6, 10), akurasi=0.972, presisi=0.965, recall=0.970, f1_score=0.967,
            latency_ms=18, throughput=250.0, error_rate=2.8, status_sistem="baik",
            catatan="Evaluasi rutin pasca penambahan aturan whitelist transaksi."
        )
    ]
    PerformanceRecord.objects.bulk_create(perfs)
    print(f"  Created {len(perfs)} PerformanceRecord records")

    # 4. ModelTransaction
    trans = []
    inputs = [
        ('application/json', 'Normal', 0.99),
        ('application/json', 'Suspicious', 0.87),
        ('application/json', 'Normal', 0.98),
        ('application/json', 'Normal', 0.99),
        ('application/json', 'Suspicious', 0.92),
        ('application/json', 'Normal', 0.96),
        ('application/json', 'Normal', 0.97),
        ('application/json', 'Suspicious', 0.95)
    ]
    for i, (tipe, pred, conf) in enumerate(inputs):
        ts = now - timedelta(minutes=i * 20)
        trans.append(ModelTransaction(
            project_id=pid,
            timestamp=ts,
            timestamp_transaksi=ts,
            model_id="iso-forest-fraud-v1",
            id_transaksi=f"TX-PRJ24-{2000 + i}",
            id_sistem="Fraud-Detection System",
            tipe_data_input=tipe,
            prediksi_model=pred,
            label_output=pred,
            probabilitas_skor=conf,
            ground_truth=pred,
            sumber_data="Core Banking Gateway",
            waktu_inferensi_ms=random.randint(15, 30),
            konteks_permintaan="Transaksi Online"
        ))
    ModelTransaction.objects.bulk_create(trans)
    print(f"  Created {len(trans)} ModelTransaction records")

    # 5. MaintenanceNote
    notes = [
        MaintenanceNote(
            project_id=pid,
            judul="Pembaruan Blacklist IP Negara Risiko Tinggi",
            deskripsi="Memperbarui daftar IP eksternal dari database fraud global.",
            staff="Razan Al Jibran", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Pembersihan Storage Database Log",
            deskripsi="Archiving log transaksi di bawah 15 Mei ke cold storage AWS S3.",
            staff="Dimas Priyono", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Scale Down Pods Kubernetes untuk Akhir Pekan",
            deskripsi="Mengatur autoscaling minimal pod diturunkan untuk efisiensi biaya operational.",
            staff="Dimas Priyono", status="on_progress"
        )
    ]
    MaintenanceNote.objects.bulk_create(notes)
    print(f"  Created {len(notes)} MaintenanceNote records")


def seed_prj2025002():
    pid = 'PRJ-2025-002'
    print(f"\nSeeding project: {pid} (Sistem Rekomendasi E-Commerce)")

    # 1. ImplementationLog
    logs = [
        ImplementationLog(
            project_id=pid, tanggal=date(2025,3,1),
            aktivitas="Analisis Kebutuhan Sistem Rekomendasi",
            penanggung_jawab="Dr. Siti Rahayu", status="selesai", versi="v0.1", hasil="berhasil",
            catatan="Requirement gathering selesai, dokumen SRS telah disetujui stakeholder.",
            lokasi_deployment="Lab AI Gedung B Lt.3", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,3,15),
            aktivitas="Perancangan Arsitektur Model Hybrid",
            penanggung_jawab="Budi Santoso, M.Kom", status="selesai", versi="v0.2", hasil="berhasil",
            catatan="Arsitektur collaborative + content-based filtering telah disetujui tim.",
            lokasi_deployment="Lab AI Gedung B Lt.3", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,4,5),
            aktivitas="Training Dataset Produk Retail 500K Item",
            penanggung_jawab="Andi Wijaya", status="selesai", versi="v0.5", hasil="berhasil",
            catatan="Dataset 500.000 item berhasil diproses. Akurasi awal 81.2%.",
            lokasi_deployment="GPU Server Rack-04", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,4,20),
            aktivitas="Integrasi API dengan Platform E-Commerce",
            penanggung_jawab="Rina Kusuma", status="selesai", versi="v0.7", hasil="berhasil",
            catatan="REST API berhasil terhubung ke platform Tokopedia sandbox.",
            lokasi_deployment="Cloud AWS ap-southeast-1", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,5,3),
            aktivitas="User Acceptance Testing (UAT) Fase 1",
            penanggung_jawab="Budi Santoso, M.Kom", status="selesai", versi="v0.8", hasil="berhasil",
            catatan="Feedback 50 user uji coba memuaskan. Bug minor pada response time diperbaiki.",
            lokasi_deployment="Cloud AWS ap-southeast-1", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,5,18),
            aktivitas="Deploy Model v1.0 ke Production",
            penanggung_jawab="Rina Kusuma", status="selesai", versi="v1.0", hasil="berhasil",
            catatan="Sistem online sepenuhnya untuk 10% traffic live user.",
            lokasi_deployment="AWS EKS cluster-prod", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,6,1),
            aktivitas="Monitoring dan Optimasi Query Database",
            penanggung_jawab="Andi Wijaya", status="selesai", versi="v1.0.1", hasil="berhasil",
            catatan="Menambahkan Redis cache layer untuk query item populer. Latency berkurang 50%.",
            lokasi_deployment="AWS EKS & Redis Cluster", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,6,15),
            aktivitas="A/B Testing Algoritma Rekomendasi Baru",
            penanggung_jawab="Budi Santoso, M.Kom", status="selesai", versi="v1.1-beta", hasil="berhasil",
            catatan="Meluncurkan skema rekomendasi berbasis graph untuk Group B.",
            lokasi_deployment="AWS EKS cluster-prod", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,7,1),
            aktivitas="Update Dataset & Retraining Model v1.1",
            penanggung_jawab="Andi Wijaya", status="proses", versi="v1.1", hasil="berhasil",
            catatan="Retraining menggunakan dataset interaksi user bulan Juni.",
            lokasi_deployment="GPU Server Rack-04", nama_sistem="RekomAI Engine"
        ),
        ImplementationLog(
            project_id=pid, tanggal=date(2025,7,10),
            aktivitas="Evaluasi Hasil A/B Testing & Feedback",
            penanggung_jawab="Dr. Siti Rahayu", status="pending", versi="v1.1", hasil="berhasil",
            catatan="Menunggu data lengkap conversion rate 30 hari untuk analisis statistik.",
            lokasi_deployment="AWS EKS cluster-prod", nama_sistem="RekomAI Engine"
        )
    ]
    ImplementationLog.objects.bulk_create(logs)
    print(f"  Created {len(logs)} ImplementationLog records")

    # 2. EnvironmentRecord
    now = timezone.now()
    envs = []
    for i in range(10):
        ts = now - timedelta(hours=i * 4)
        envs.append(EnvironmentRecord(
            project_id=pid,
            timestamp=ts,
            cpu_usage=round(random.uniform(30.0, 80.0), 1),
            memory_usage=round(random.uniform(60.0, 90.0), 1),
            disk_usage=55.4,
            response_time=random.randint(35, 110),
            uptime=f"{72 + i * 4} jam"
        ))
    EnvironmentRecord.objects.bulk_create(envs)
    print(f"  Created {len(envs)} EnvironmentRecord records")

    # 3. PerformanceRecord
    perfs = [
        PerformanceRecord(
            project_id=pid, nama_sistem="RekomAI Engine",
            tanggal_evaluasi=date(2025, 4, 5), akurasi=0.812, presisi=0.805, recall=0.820, f1_score=0.816,
            latency_ms=90, throughput=80.0, error_rate=5.5, status_sistem="baik",
            catatan="Training offline awal."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="RekomAI Engine",
            tanggal_evaluasi=date(2025, 5, 18), akurasi=0.871, presisi=0.865, recall=0.878, f1_score=0.872,
            latency_ms=75, throughput=120.0, error_rate=4.1, status_sistem="baik",
            catatan="Performance pasca UAT & deployment production."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="RekomAI Engine",
            tanggal_evaluasi=date(2025, 6, 1), akurasi=0.883, presisi=0.879, recall=0.888, f1_score=0.884,
            latency_ms=42, throughput=210.0, error_rate=1.8, status_sistem="baik",
            catatan="Optimasi latency signifikan setelah integrasi Redis Cache."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="RekomAI Engine",
            tanggal_evaluasi=date(2025, 6, 15), akurasi=0.895, presisi=0.889, recall=0.902, f1_score=0.895,
            latency_ms=45, throughput=230.0, error_rate=2.0, status_sistem="baik",
            catatan="Hasil A/B Testing kelompok algoritma rekomendasi graph."
        ),
        PerformanceRecord(
            project_id=pid, nama_sistem="RekomAI Engine",
            tanggal_evaluasi=date(2025, 7, 1), akurasi=0.901, presisi=0.895, recall=0.908, f1_score=0.901,
            latency_ms=44, throughput=245.0, error_rate=1.9, status_sistem="baik",
            catatan="Peningkatan akurasi setelah retraining data terbaru."
        )
    ]
    PerformanceRecord.objects.bulk_create(perfs)
    print(f"  Created {len(perfs)} PerformanceRecord records")

    # 4. ModelTransaction
    trans = []
    inputs = [
        ('application/json', 'electronics_list', 0.95),
        ('application/json', 'fashion_list', 0.88),
        ('application/json', 'home_appliances_list', 0.91),
        ('application/json', 'books_list', 0.97),
        ('application/json', 'electronics_list', 0.94),
        ('application/json', 'groceries_list', 0.86),
        ('application/json', 'fashion_list', 0.90),
        ('application/json', 'sports_equipment_list', 0.89)
    ]
    for i, (tipe, pred, conf) in enumerate(inputs):
        ts = now - timedelta(minutes=i * 10)
        trans.append(ModelTransaction(
            project_id=pid,
            timestamp=ts,
            timestamp_transaksi=ts,
            model_id="als-collaborative-rec-v2",
            id_transaksi=f"TX-PRJ25-{3000 + i}",
            id_sistem="RekomAI Engine",
            tipe_data_input=tipe,
            prediksi_model=pred,
            label_output=pred,
            probabilitas_skor=conf,
            ground_truth=pred if random.random() > 0.15 else "other_list",
            sumber_data="App Event Stream",
            waktu_inferensi_ms=random.randint(30, 60),
            konteks_permintaan="Homepage Feed Widget"
        ))
    ModelTransaction.objects.bulk_create(trans)
    print(f"  Created {len(trans)} ModelTransaction records")

    # 5. MaintenanceNote
    notes = [
        MaintenanceNote(
            project_id=pid,
            judul="Clear Redis Recommendation Cache",
            deskripsi="Pembersihan cache item lama karena perubahan kategori master katalog produk.",
            staff="Andi Wijaya", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Retune Matrix Factorization Hyperparameters",
            deskripsi="Menyesuaikan nilai alpha dan regularization untuk mengatasi feedback loop bias.",
            staff="Budi Santoso, M.Kom", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Update User Demographic Feature Map",
            deskripsi="Eksport data demografi terbaru dari CRM database ke feature store AI.",
            staff="Rina Kusuma", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Optimasi Query Join Spark-SQL",
            deskripsi="Re-partition cluster Spark agar waktu pipeline ETL data training di bawah 1 jam.",
            staff="Andi Wijaya", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Investigasi Penurunan Klik Rekomendasi Fashion",
            deskripsi="Analisis mengapa rasio CTR kelompok fashion menurun pasca update katalog libur sekolah.",
            staff="Dr. Siti Rahayu", status="completed"
        ),
        MaintenanceNote(
            project_id=pid,
            judul="Migrasi Cluster Redis AWS ElastiCache",
            deskripsi="Upgrade size instance Redis untuk mengantisipasi lonjakan trafik promo akhir bulan.",
            staff="Rina Kusuma", status="on_progress"
        )
    ]
    MaintenanceNote.objects.bulk_create(notes)
    print(f"  Created {len(notes)} MaintenanceNote records")


if __name__ == '__main__':
    clean_database()
    seed_tif2()
    seed_prj2024001()
    seed_prj2025002()
    print("\nDatabase seeding completed successfully for all projects!")
