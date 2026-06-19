import json
from datetime import datetime
from pathlib import Path

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt

from .models import (
    ImplementationLog, LogImage, MaintenanceNote,
    MaintenanceAttachment, ModelTransaction, EnvironmentRecord, PerformanceRecord,
    UserProfile,
)

ALLOWED_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp")

# ── Dummy projects (will be replaced by external API) ──────────
DUMMY_PROJECTS = [
    {
        "id": "TIF-2",
        "created_at": "2026-05-22",
        "nama": "Sitem Cerdas Dummy TIF-2",
        "deskripsi": "Project dummy sementara untuk integrasi sebelum API eksternal project tersedia.",
        "status": "active",
        "deadline": "2026-12-31",
        "tim": "Tim MLOps B",
        "anggota": 4,
        "refined_at": "2026-06-19 17:00:00",
        "refined_by": "Divisi Intelligence Creation",
        "refinement_status": "Selesai",
    },
    {
        "id": "PRJ-2024-001",
        "created_at": "2026-05-11",
        "nama": "Sistem Deteksi Anomali Transaksi (PRJ-2024-001)",
        "deskripsi": "Project deteksi anomali pada transaksi keuangan secara real-time menggunakan model machine learning isolation forest.",
        "status": "completed",
        "deadline": "2026-06-30",
        "tim": "Tim Security AI",
        "anggota": 3,
        "refined_at": "2026-06-19 17:10:00",
        "refined_by": "Divisi Security & Compliance",
        "refinement_status": "Selesai",
    },
    {
        "id": "PRJ-2025-002",
        "created_at": "2025-03-01",
        "nama": "Sistem Rekomendasi E-Commerce (PRJ-2025-002)",
        "deskripsi": "Sistem rekomendasi hybrid berbasis collaborative filtering dan content-based filtering untuk produk retail skala besar.",
        "status": "active",
        "deadline": "2025-09-30",
        "tim": "Tim Rekomendasi & Personalization",
        "anggota": 6,
        "refined_at": "2026-06-19 17:15:00",
        "refined_by": "Divisi Data Intelligence",
        "refinement_status": "Selesai",
    },
]


# ── Helpers ────────────────────────────────────────────────────

def _get_request_data(request):
    if request.content_type and "application/json" in request.content_type:
        if not hasattr(request, "_cached_json"):
            try:
                request._cached_json = json.loads(request.body or "{}")
            except json.JSONDecodeError:
                raise ValueError("Format JSON tidak valid.")
        return request._cached_json
    return request.POST


def _get_project_id(request):
    # Try header first (ideal for JWT clients like Flutter)
    project_id = None
    if hasattr(request, "headers"):
        project_id = request.headers.get("X-Project-ID") or request.headers.get("x-project-id")
    if not project_id:
        project_id = request.META.get("HTTP_X_PROJECT_ID") or request.META.get("HTTP_PROJECT_ID")
        
    if project_id:
        return project_id
    # Try query parameters
    project_id = request.GET.get("project_id")
    if project_id:
        return project_id
    # Try JSON request body or POST data
    try:
        data = _get_request_data(request)
        if isinstance(data, dict):
            project_id = data.get("project_id")
            if project_id:
                return project_id
    except Exception:
        pass
    # Fallback to session (web clients)
    return request.session.get("project_id", "")


def _get_value(data, *keys, default=""):
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return value
    return default


def _get_uploaded_files(request, field_name):
    files = request.FILES.getlist(field_name)
    if files:
        return files
    single_file = request.FILES.get(field_name)
    return [single_file] if single_file else []


def _get_uploaded_images(request):
    return _get_uploaded_files(request, "gambar")


def _validate_uploaded_images(files):
    for file in files:
        content_type = (getattr(file, "content_type", "") or "").lower()
        file_name = (getattr(file, "name", "") or "").lower()
        if content_type.startswith("image/"):
            continue
        if file_name.endswith(ALLOWED_IMAGE_EXTENSIONS):
            continue
        raise ValueError("File yang diupload harus berupa gambar.")


def _delete_stored_file(field_file):
    if field_file and field_file.name:
        field_file.delete(save=False)


def _replace_log_images(log, uploaded_images):
    if not uploaded_images:
        return
    _delete_stored_file(log.gambar)
    existing_images = list(log.images.all())
    for image in existing_images:
        _delete_stored_file(image.gambar)
    if existing_images:
        log.images.all().delete()
    log.gambar = uploaded_images[0]
    log.save(update_fields=["gambar"])
    for extra_image in uploaded_images[1:]:
        LogImage.objects.create(log=log, gambar=extra_image)


def _serialize_log(log):
    gambar_url = log.gambar.url if log.gambar else ""
    image_urls = [gambar_url] if gambar_url else []
    image_urls.extend(image.gambar.url for image in log.images.all() if image.gambar)
    return {
        "id": log.id,
        "project_id": log.project_id,
        "tanggal": str(log.tanggal) if log.tanggal else "",
        "aktivitas": log.aktivitas,
        "penanggung_jawab": log.penanggung_jawab,
        "status": log.status,
        "versi": log.versi,
        "hasil": log.hasil,
        "catatan": log.catatan,
        "gambar_url": gambar_url,
        "image_urls": image_urls,
        "lokasi_deployment": log.lokasi_deployment,
        "nama_sistem": log.nama_sistem,
    }


def _get_staff_name(user):
    return (user.first_name or "").strip() or (user.get_username() or "").strip()


def _replace_note_attachments(note, uploaded_files):
    if not uploaded_files:
        return
    existing_attachments = list(note.attachments.all())
    for attachment in existing_attachments:
        _delete_stored_file(attachment.file)
    if existing_attachments:
        note.attachments.all().delete()
    for uploaded_file in uploaded_files:
        MaintenanceAttachment.objects.create(note=note, file=uploaded_file)


def _delete_note_attachments(note):
    attachments = list(note.attachments.all())
    for attachment in attachments:
        _delete_stored_file(attachment.file)
    if attachments:
        note.attachments.all().delete()


def _serialize_note(note):
    attachments = []
    for attachment in note.attachments.all():
        if not attachment.file:
            continue
        file_name = Path(attachment.file.name).name
        attachments.append({
            "id": attachment.id,
            "name": file_name or "Lampiran",
            "url": attachment.file.url,
            "is_image": Path(file_name).suffix.lower() in ALLOWED_IMAGE_EXTENSIONS,
        })

    return {
        "id": note.id,
        "judul": note.judul,
        "deskripsi": note.deskripsi,
        "staff": note.staff,
        "status": note.status,
        "created_at": note.created_at.strftime("%d %b %Y, %H:%M"),
        "created_at_iso": note.created_at.isoformat(),
        "attachment_count": len(attachments),
        "attachments": attachments,
    }


def _serialize_profile(request, user, profile):
    display_name = (user.first_name or "").strip() or user.username
    profile_email = (user.email or user.username).strip()
    profile_picture_url = (
        request.build_absolute_uri(profile.profile_picture.url)
        if profile.profile_picture else ""
    )
    return {
        "name": display_name,
        "email": profile_email,
        "profile_picture_url": profile_picture_url,
        "active_project_id": request.session.get("project_id", "").strip(),
        "active_project_name": request.session.get("project_name", "").strip(),
    }


def _format_datetime(value):
    if not value:
        return "-"
    return timezone.localtime(value).strftime("%d %b %Y, %H:%M")


def _format_date(value):
    if not value:
        return "-"
    return value.strftime("%d %b %Y")


def _format_number(value, suffix="", decimals=1):
    if value is None:
        return "-"
    return f"{value:.{decimals}f}{suffix}"


def _format_int(value, suffix=""):
    if value is None:
        return "-"
    return f"{int(round(value))}{suffix}"


def _format_fraction_percent(value):
    if value is None:
        return "-"
    return f"{value * 100:.1f}%"


def _avg(values):
    clean_values = [value for value in values if value is not None]
    if not clean_values:
        return None
    return sum(clean_values) / len(clean_values)


def _project_metadata(project_id, project_name=""):
    project = next(
        (item.copy() for item in DUMMY_PROJECTS if str(item.get("id", "")) == project_id),
        None,
    )
    if not project:
        project = {
            "id": project_id,
            "nama": project_name or project_id,
            "created_at": "",
            "deskripsi": "Project eksternal.",
            "status": "",
            "deadline": "",
            "tim": "",
            "anggota": "",
        }
    if project_name:
        project["nama"] = project_name
    project.setdefault("nama", project_id)
    project.setdefault("created_at", "")
    project.setdefault("deskripsi", "-")
    project.setdefault("status", "-")
    project.setdefault("deadline", "-")
    project.setdefault("tim", "-")
    project.setdefault("anggota", "-")
    return project


def _report_status_counts(items, key):
    counts = {}
    for item in items:
        label = item.get(key) or "-"
        counts[label] = counts.get(label, 0) + 1
    return [{"label": label, "count": count} for label, count in counts.items()]


def _report_top_count_display(items, key):
    counts = {}
    for item in items:
        label = item.get(key) or "-"
        counts[label] = counts.get(label, 0) + 1
    if not counts:
        return "-"
    label, count = max(counts.items(), key=lambda entry: (entry[1], entry[0]))
    return f"{label} ({count})"


def _build_project_report_context(request, project_id, project_name=""):
    log_status_labels = {"proses": "Proses", "selesai": "Selesai", "pending": "Pending"}
    log_result_labels = {"berhasil": "Berhasil", "gagal": "Gagal"}
    note_status_labels = {
        "scheduled": "Scheduled",
        "on_progress": "On Progress",
        "completed": "Completed",
    }
    performance_status_labels = {
        "baik": "Baik",
        "perlu_perhatian": "Perlu Perhatian",
        "kritis": "Kritis",
    }

    logs_qs = ImplementationLog.objects.prefetch_related("images").filter(
        project_id=project_id
    ).order_by("tanggal", "created_at")
    notes_qs = MaintenanceNote.objects.prefetch_related("attachments").filter(
        project_id=project_id
    ).order_by("created_at")
    transactions_qs = ModelTransaction.objects.filter(project_id=project_id).order_by(
        "timestamp_transaksi", "timestamp"
    )
    environment_qs = EnvironmentRecord.objects.filter(project_id=project_id).order_by("timestamp")
    performance_qs = PerformanceRecord.objects.filter(project_id=project_id).order_by(
        "tanggal_evaluasi", "created_at"
    )

    logs = []
    for log in logs_qs:
        item = _serialize_log(log)
        item.update({
            "tanggal_display": _format_date(log.tanggal),
            "created_at_display": _format_datetime(log.created_at),
            "status_label": log_status_labels.get(log.status, log.status or "-"),
            "hasil_label": log_result_labels.get(log.hasil, log.hasil or "-"),
        })
        logs.append(item)

    notes = []
    for note in notes_qs:
        item = _serialize_note(note)
        item["status_label"] = note_status_labels.get(note.status, note.status or "-")
        notes.append(item)

    transactions = []
    for transaction in transactions_qs:
        confidence_percent = (
            transaction.probabilitas_skor * 100
            if transaction.probabilitas_skor is not None else None
        )
        item = _serialize_transaction(transaction)
        item.update({
            "timestamp_display": _format_datetime(
                transaction.timestamp_transaksi or transaction.timestamp
            ),
            "confidence_percent": confidence_percent,
            "confidence_display": _format_number(confidence_percent, "%", 1),
            "inference_display": _format_int(transaction.waktu_inferensi_ms, " ms"),
        })
        transactions.append(item)

    environment_records = []
    for record in environment_qs:
        environment_records.append({
            **_serialize_env(record),
            "timestamp_display": _format_datetime(record.timestamp),
            "cpu_display": _format_number(record.cpu_usage, "%", 1),
            "memory_display": _format_number(record.memory_usage, "%", 1),
            "disk_display": _format_number(record.disk_usage, "%", 1),
            "response_display": _format_int(record.response_time, " ms"),
        })

    performance_records = []
    for record in performance_qs:
        performance_records.append({
            **_serialize_perf(record),
            "tanggal_display": _format_date(record.tanggal_evaluasi),
            "akurasi_percent": record.akurasi * 100 if record.akurasi is not None else None,
            "presisi_percent": record.presisi * 100 if record.presisi is not None else None,
            "recall_percent": record.recall * 100 if record.recall is not None else None,
            "f1_percent": record.f1_score * 100 if record.f1_score is not None else None,
            "akurasi_display": _format_fraction_percent(record.akurasi),
            "presisi_display": _format_fraction_percent(record.presisi),
            "recall_display": _format_fraction_percent(record.recall),
            "f1_display": _format_fraction_percent(record.f1_score),
            "latency_display": _format_int(record.latency_ms, " ms"),
            "throughput_display": _format_number(record.throughput, " req/s", 1),
            "error_rate_display": _format_number(record.error_rate, "%", 2),
            "status_label": performance_status_labels.get(
                record.status_sistem, record.status_sistem or "-"
            ),
        })

    chart_data = {
        "performance": [
            {
                "label": item["tanggal_display"] if item["tanggal_display"] != "-" else item["created_at"][:10],
                "akurasi": item["akurasi_percent"],
                "presisi": item["presisi_percent"],
                "recall": item["recall_percent"],
                "f1_score": item["f1_percent"],
                "latency_ms": item["latency_ms"],
                "throughput": item["throughput"],
                "error_rate": item["error_rate"],
                "status": item["status_label"],
            }
            for item in performance_records
        ],
        "environment": [
            {
                "label": item["timestamp_display"],
                "cpu_usage": item["cpu_usage"],
                "memory_usage": item["memory_usage"],
                "disk_usage": item["disk_usage"],
                "response_time": item["response_time"],
            }
            for item in environment_records
        ],
        "transactions": [
            {
                "label": item["timestamp_display"],
                "confidence_percent": item["confidence_percent"],
                "waktu_inferensi_ms": item["waktu_inferensi_ms"],
                "model_id": item["model_id"] or "-",
                "tipe_data_input": item["tipe_data_input"] or "-",
                "prediksi_model": item["prediksi_model"] or "-",
            }
            for item in transactions
        ],
        "log_status_counts": _report_status_counts(logs, "status_label"),
        "note_status_counts": _report_status_counts(notes, "status_label"),
        "performance_status_counts": _report_status_counts(performance_records, "status_label"),
    }

    total_records = (
        len(logs) + len(notes) + len(transactions) +
        len(environment_records) + len(performance_records)
    )
    summary = {
        "total_records": total_records,
        "logs": len(logs),
        "notes": len(notes),
        "transactions": len(transactions),
        "environment": len(environment_records),
        "performance": len(performance_records),
        "avg_accuracy": _format_fraction_percent(_avg([item["akurasi"] for item in performance_records])),
        "avg_latency": _format_int(_avg([item["latency_ms"] for item in performance_records]), " ms"),
        "avg_confidence": _format_number(_avg([item["confidence_percent"] for item in transactions]), "%", 1),
        "avg_cpu": _format_number(_avg([item["cpu_usage"] for item in environment_records]), "%", 1),
        "avg_memory": _format_number(_avg([item["memory_usage"] for item in environment_records]), "%", 1),
        "avg_disk": _format_number(_avg([item["disk_usage"] for item in environment_records]), "%", 1),
        "avg_response": _format_int(_avg([item["response_time"] for item in environment_records]), " ms"),
        "top_model_id": _report_top_count_display(transactions, "model_id"),
        "top_input_type": _report_top_count_display(transactions, "tipe_data_input"),
    }

    return {
        "project": _project_metadata(project_id, project_name),
        "project_id": project_id,
        "generated_at": _format_datetime(timezone.now()),
        "generated_by": _get_staff_name(request.user) or request.user.username,
        "summary": summary,
        "logs": logs,
        "notes": notes,
        "transactions": transactions,
        "environment_records": environment_records,
        "performance_records": performance_records,
        "has_log_images": any(item["image_urls"] for item in logs),
        "has_note_attachments": any(item["attachments"] for item in notes),
        "chart_data": chart_data,
        "auto_print": request.GET.get("print") == "1",
    }


# ── Guard decorator ─────────────────────────────────────────────

def require_project(view_func):
    """Redirect to project selection if no project is in session."""
    def wrapper(request, *args, **kwargs):
        if not request.session.get("project_id"):
            return redirect("pilih_project")
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


# ── Page Views ──────────────────────────────────────────────────

def landing_page(request):
    return render(request, "landing-page.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("pilih_project")
    return render(request, "login.html")


@login_required
def pilih_project(request):
    return render(request, "pilih-project.html")


@login_required
def project_report(request):
    project_id = (request.GET.get("project_id") or request.session.get("project_id", "")).strip()
    project_name = (request.GET.get("project_name") or request.session.get("project_name", "")).strip()
    if not project_id:
        return redirect("pilih_project")

    context = _build_project_report_context(request, project_id, project_name)
    return render(request, "project-report.html", context)


@login_required
@require_project
def menu_fitur(request):
    active_project_id = request.session.get("project_id", "").strip()
    active_project_name = request.session.get("project_name", "").strip() or active_project_id
    return render(request, "menu-fitur.html", {
        "active_project_id": active_project_id,
        "active_project_name": active_project_name,
    })


@login_required
def profile_page(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        section = (request.POST.get("section") or "profile-top").strip()

        try:
            if action == "update_name":
                full_name = (request.POST.get("full_name") or "").strip()
                if not full_name:
                    raise ValueError("Nama lengkap wajib diisi.")

                request.user.first_name = full_name
                request.user.save(update_fields=["first_name"])
                messages.success(request, "Nama berhasil diperbarui.")

            elif action == "update_email":
                email = (request.POST.get("email") or "").strip().lower()
                if not email:
                    raise ValueError("Email wajib diisi.")

                email_exists = User.objects.exclude(pk=request.user.pk).filter(
                    username__iexact=email
                ).exists()
                if email_exists:
                    raise ValueError("Email tersebut sudah digunakan akun lain.")

                request.user.username = email
                request.user.email = email
                request.user.save(update_fields=["username", "email"])
                messages.success(request, "Email berhasil diperbarui.")

            elif action == "update_password":
                current_password = request.POST.get("current_password") or ""
                new_password = request.POST.get("new_password") or ""
                confirm_password = request.POST.get("confirm_password") or ""

                if not request.user.check_password(current_password):
                    raise ValueError("Password saat ini tidak sesuai.")
                if not new_password:
                    raise ValueError("Password baru wajib diisi.")
                if new_password != confirm_password:
                    raise ValueError("Konfirmasi password tidak cocok.")

                validate_password(new_password, request.user)
                request.user.set_password(new_password)
                request.user.save(update_fields=["password"])
                update_session_auth_hash(request, request.user)
                messages.success(request, "Password berhasil diperbarui.")

            elif action == "update_photo":
                uploaded_photo = request.FILES.get("profile_picture")
                if not uploaded_photo:
                    raise ValueError("Silakan pilih gambar terlebih dahulu.")

                _validate_uploaded_images([uploaded_photo])
                _delete_stored_file(profile.profile_picture)
                profile.profile_picture = uploaded_photo
                profile.save(update_fields=["profile_picture"])
                messages.success(request, "Foto profil berhasil diperbarui.")

            else:
                raise ValueError("Aksi profil tidak dikenali.")

        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        except ValueError as error:
            messages.error(request, str(error))
        except Exception as error:
            messages.error(request, f"Terjadi kesalahan saat menyimpan profil: {error}")

        return redirect(f"{reverse('profile_page')}#{section}")

    display_name = (request.user.first_name or "").strip() or request.user.username
    back_url_name = "menu_fitur" if request.session.get("project_id") else "pilih_project"

    context = {
        "display_name": display_name,
        "profile_email": (request.user.email or request.user.username).strip(),
        "profile_picture_url": profile.profile_picture.url if profile.profile_picture else "",
        "active_project_name": request.session.get("project_name", "").strip(),
        "active_project_id": request.session.get("project_id", "").strip(),
        "back_url_name": back_url_name,
    }
    return render(request, "profile-page.html", context)


def tentang_kami(request):
    return render(request, "tentang-kami.html")


@login_required
@require_project
@never_cache
def implementation_log2(request):
    return render(request, "implementation-log2.html")


@login_required
@require_project
def maintenance_notes(request):
    return render(request, "maintenance-notes.html")


@login_required
@require_project
def model_transaction_log(request):
    return render(request, "model-transaction-log.html")


@login_required
@require_project
def environment_monitoring(request):
    return render(request, "environment-monitoring.html")


@login_required
@require_project
def performance_monitoring(request):
    return render(request, "performance-monitoring.html")


def logout_view(request):
    request.session.flush()
    logout(request)
    return redirect("landing_page")


# ── API: Auth ───────────────────────────────────────────────────

@csrf_exempt
def register_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            email = data.get("email")
            password = data.get("password")
            full_name = data.get("name")
            if User.objects.filter(username=email).exists():
                return JsonResponse({"message": "Email sudah terdaftar!"}, status=400)
            user = User.objects.create_user(username=email, email=email, password=password)
            user.first_name = full_name
            user.save()
            return JsonResponse({"message": "Registrasi berhasil! Silakan login."})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "Invalid request"}, status=400)


@csrf_exempt
def login_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            email = data.get("email")
            password = data.get("password")
            user = authenticate(request, username=email, password=password)
            if user is not None:
                login(request, user)
                from rest_framework_simplejwt.tokens import RefreshToken
                refresh = RefreshToken.for_user(user)
                return JsonResponse({
                    "message": "success",
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                    "user": {
                        "email": user.email,
                        "name": user.first_name or user.username
                    }
                })
            return JsonResponse({"message": "Email atau password salah!"}, status=400)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "Invalid request"}, status=400)


# ── API: Projects ───────────────────────────────────────────────

@login_required
def project_list_api(request):
    """Return projects — dummy list (replace with external API call later)."""
    try:
        # TODO: replace with actual external API call:
        # response = requests.get(EXTERNAL_API_URL, headers={...}, timeout=5)
        # projects = response.json()
        projects = DUMMY_PROJECTS
    except Exception:
        projects = DUMMY_PROJECTS
    return JsonResponse(projects, safe=False)


@csrf_exempt
@login_required
def select_project_api(request):
    """Save selected project to session."""
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            project_id = data.get("project_id", "").strip()
            project_name = data.get("project_name", "").strip()
            if not project_id:
                return JsonResponse({"message": "project_id wajib diisi."}, status=400)
            request.session["project_id"] = project_id
            request.session["project_name"] = project_name
            request.session.modified = True
            return JsonResponse({"message": "success", "project_id": project_id})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@login_required
def current_project_api(request):
    """Return the currently selected project info from session."""
    project_id = request.session.get("project_id", "")
    project_name = request.session.get("project_name", "")
    return JsonResponse({"project_id": project_id, "project_name": project_name})


# ── API: Profile ───────────────────────────────────────────────

@login_required
def profile_api(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return JsonResponse(_serialize_profile(request, request.user, profile))


@csrf_exempt
@login_required
def update_profile_name_api(request):
    if request.method != "POST":
        return JsonResponse({"message": "invalid request"}, status=400)
    try:
        data = _get_request_data(request)
        full_name = (data.get("full_name") or "").strip()
        if not full_name:
            return JsonResponse({"message": "Nama lengkap wajib diisi."}, status=400)
        request.user.first_name = full_name
        request.user.save(update_fields=["first_name"])
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return JsonResponse({
            "message": "Nama berhasil diperbarui.",
            "profile": _serialize_profile(request, request.user, profile),
        })
    except Exception as error:
        return JsonResponse({"message": str(error)}, status=400)


@csrf_exempt
@login_required
def update_profile_email_api(request):
    if request.method != "POST":
        return JsonResponse({"message": "invalid request"}, status=400)
    try:
        data = _get_request_data(request)
        email = (data.get("email") or "").strip().lower()
        if not email:
            return JsonResponse({"message": "Email wajib diisi."}, status=400)
        email_exists = User.objects.exclude(pk=request.user.pk).filter(
            username__iexact=email
        ).exists()
        if email_exists:
            return JsonResponse({"message": "Email tersebut sudah digunakan akun lain."}, status=400)
        request.user.username = email
        request.user.email = email
        request.user.save(update_fields=["username", "email"])
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return JsonResponse({
            "message": "Email berhasil diperbarui.",
            "profile": _serialize_profile(request, request.user, profile),
        })
    except Exception as error:
        return JsonResponse({"message": str(error)}, status=400)


@csrf_exempt
@login_required
def update_profile_password_api(request):
    if request.method != "POST":
        return JsonResponse({"message": "invalid request"}, status=400)
    try:
        data = _get_request_data(request)
        current_password = data.get("current_password") or ""
        new_password = data.get("new_password") or ""
        confirm_password = data.get("confirm_password") or ""

        if not request.user.check_password(current_password):
            return JsonResponse({"message": "Password saat ini tidak sesuai."}, status=400)
        if not new_password:
            return JsonResponse({"message": "Password baru wajib diisi."}, status=400)
        if new_password != confirm_password:
            return JsonResponse({"message": "Konfirmasi password tidak cocok."}, status=400)

        validate_password(new_password, request.user)
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return JsonResponse({"message": "Password berhasil diperbarui."})
    except ValidationError as error:
        return JsonResponse({"message": " ".join(error.messages)}, status=400)
    except Exception as error:
        return JsonResponse({"message": str(error)}, status=400)


@csrf_exempt
@login_required
def update_profile_photo_api(request):
    if request.method != "POST":
        return JsonResponse({"message": "invalid request"}, status=400)
    try:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        uploaded_photo = request.FILES.get("profile_picture")
        if not uploaded_photo:
            return JsonResponse({"message": "Silakan pilih gambar terlebih dahulu."}, status=400)

        _validate_uploaded_images([uploaded_photo])
        _delete_stored_file(profile.profile_picture)
        profile.profile_picture = uploaded_photo
        profile.save(update_fields=["profile_picture"])

        return JsonResponse({
            "message": "Foto profil berhasil diperbarui.",
            "profile": _serialize_profile(request, request.user, profile),
        })
    except Exception as error:
        return JsonResponse({"message": str(error)}, status=400)


# ── API: Implementation Logs ─────────────────────────────────────

@login_required
def log_list_api(request):
    pid = _get_project_id(request)
    logs = ImplementationLog.objects.prefetch_related("images").filter(
        project_id=pid
    ).order_by("-created_at")
    return JsonResponse([_serialize_log(log) for log in logs], safe=False)


@login_required
def log_detail_api(request, log_id):
    pid = _get_project_id(request)
    log = get_object_or_404(
        ImplementationLog.objects.prefetch_related("images"),
        id=log_id, project_id=pid
    )
    return JsonResponse(_serialize_log(log))


@csrf_exempt
@login_required
def create_log_api(request):
    if request.method == "POST":
        try:
            data = _get_request_data(request)
            uploaded_images = _get_uploaded_images(request)
            _validate_uploaded_images(uploaded_images)
            log = ImplementationLog.objects.create(
                project_id=_get_project_id(request),
                tanggal=_get_value(data, "tanggal", default=None) or None,
                aktivitas=_get_value(data, "aktivitas"),
                penanggung_jawab=_get_staff_name(request.user),
                status=_get_value(data, "status", default="proses"),
                versi=_get_value(data, "versi", default="v1.0"),
                hasil=_get_value(data, "hasil", default="berhasil"),
                catatan=_get_value(data, "catatan"),
                lokasi_deployment=_get_value(data, "lokasi_deployment", "lokasiDeployment"),
                nama_sistem=_get_value(data, "nama_sistem", "namaSistem"),
            )
            _replace_log_images(log, uploaded_images)
            return JsonResponse({"message": "success", "id": log.id, "log": _serialize_log(log)})
        except (ValueError, Exception) as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def update_log_api(request, log_id):
    if request.method == "POST":
        try:
            data = _get_request_data(request)
            log = ImplementationLog.objects.get(id=log_id, project_id=_get_project_id(request))
            uploaded_images = _get_uploaded_images(request)
            _validate_uploaded_images(uploaded_images)
            log.tanggal = _get_value(data, "tanggal", default=log.tanggal) or None
            log.aktivitas = _get_value(data, "aktivitas", default=log.aktivitas)
            log.penanggung_jawab = _get_staff_name(request.user)
            log.status = _get_value(data, "status", default=log.status)
            log.versi = _get_value(data, "versi", default=log.versi)
            log.hasil = _get_value(data, "hasil", default=log.hasil)
            log.catatan = _get_value(data, "catatan", default=log.catatan)
            log.lokasi_deployment = _get_value(data, "lokasi_deployment", "lokasiDeployment", default=log.lokasi_deployment)
            log.nama_sistem = _get_value(data, "nama_sistem", "namaSistem", default=log.nama_sistem)
            log.save()
            _replace_log_images(log, uploaded_images)
            return JsonResponse({"message": "success"})
        except ImplementationLog.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
        except (ValueError, Exception) as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def delete_log_api(request, log_id):
    if request.method == "DELETE":
        try:
            log = ImplementationLog.objects.get(id=log_id, project_id=_get_project_id(request))
            _delete_stored_file(log.gambar)
            for image in list(log.images.all()):
                _delete_stored_file(image.gambar)
            log.delete()
            return JsonResponse({"message": "deleted"})
        except ImplementationLog.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
    return JsonResponse({"message": "invalid request"}, status=400)


# ── API: Maintenance Notes ──────────────────────────────────────

@login_required
def note_list_api(request):
    pid = _get_project_id(request)
    notes = MaintenanceNote.objects.prefetch_related("attachments").filter(project_id=pid).order_by("-created_at")
    return JsonResponse([_serialize_note(n) for n in notes], safe=False)


@csrf_exempt
@login_required
def create_note_api(request):
    if request.method == "POST":
        try:
            data = _get_request_data(request)
            uploaded_files = _get_uploaded_files(request, "lampiran")
            note = MaintenanceNote.objects.create(
                project_id=_get_project_id(request),
                judul=_get_value(data, "judul"),
                deskripsi=_get_value(data, "deskripsi"),
                staff=_get_staff_name(request.user),
                status=_get_value(data, "status", default="scheduled"),
            )
            _replace_note_attachments(note, uploaded_files)
            return JsonResponse({"message": "success", "id": note.id, "note": _serialize_note(note)})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def update_note_api(request, note_id):
    if request.method == "POST":
        try:
            data = _get_request_data(request)
            note = MaintenanceNote.objects.prefetch_related("attachments").get(id=note_id, project_id=_get_project_id(request))
            uploaded_files = _get_uploaded_files(request, "lampiran")
            note.judul = _get_value(data, "judul", default=note.judul)
            note.deskripsi = _get_value(data, "deskripsi", default=note.deskripsi)
            note.staff = _get_staff_name(request.user)
            note.status = _get_value(data, "status", default=note.status)
            note.save()
            _replace_note_attachments(note, uploaded_files)
            return JsonResponse({"message": "success"})
        except MaintenanceNote.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def delete_note_api(request, note_id):
    if request.method == "DELETE":
        try:
            note = MaintenanceNote.objects.prefetch_related("attachments").get(id=note_id, project_id=_get_project_id(request))
            _delete_note_attachments(note)
            note.delete()
            return JsonResponse({"message": "deleted"})
        except MaintenanceNote.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
    return JsonResponse({"message": "invalid request"}, status=400)


# ── API: Model Transactions ─────────────────────────────────────

def _serialize_transaction(t):
    return {
        "id": t.id, "project_id": t.project_id,
        "model_id": t.model_id, "id_transaksi": t.id_transaksi,
        "id_sistem": t.id_sistem, "tipe_data_input": t.tipe_data_input,
        "prediksi_model": t.prediksi_model, "label_output": t.label_output,
        "probabilitas_skor": t.probabilitas_skor, "ground_truth": t.ground_truth,
        "sumber_data": t.sumber_data, "waktu_inferensi_ms": t.waktu_inferensi_ms,
        "konteks_permintaan": t.konteks_permintaan,
        "timestamp_transaksi": t.timestamp_transaksi.isoformat() if t.timestamp_transaksi else None,
        "timestamp": t.timestamp.isoformat(),
    }


@login_required
def transaction_list_api(request):
    pid = _get_project_id(request)
    items = ModelTransaction.objects.filter(project_id=pid).order_by("-timestamp")
    return JsonResponse([_serialize_transaction(t) for t in items], safe=False)


@csrf_exempt
@login_required
def create_transaction_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            ts_raw = data.get("timestamp_transaksi")
            ts = None
            if ts_raw:
                try:
                    ts = datetime.fromisoformat(ts_raw)
                    if timezone.is_naive(ts):
                        ts = timezone.make_aware(ts)
                except ValueError:
                    ts = None
            t = ModelTransaction.objects.create(
                project_id=_get_project_id(request),
                model_id=data.get("model_id", ""),
                id_transaksi=data.get("id_transaksi", ""),
                id_sistem=data.get("id_sistem", ""),
                tipe_data_input=data.get("tipe_data_input", ""),
                prediksi_model=data.get("prediksi_model", ""),
                label_output=data.get("label_output", ""),
                probabilitas_skor=data.get("probabilitas_skor"),
                ground_truth=data.get("ground_truth", ""),
                sumber_data=data.get("sumber_data", ""),
                waktu_inferensi_ms=data.get("waktu_inferensi_ms"),
                konteks_permintaan=data.get("konteks_permintaan", ""),
                timestamp_transaksi=ts or timezone.now(),
            )
            return JsonResponse({"message": "success", "id": t.id})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def update_transaction_api(request, transaction_id):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            t = ModelTransaction.objects.get(id=transaction_id, project_id=_get_project_id(request))
            for field in ["model_id","id_transaksi","id_sistem","tipe_data_input",
                          "prediksi_model","label_output","probabilitas_skor",
                          "ground_truth","sumber_data","waktu_inferensi_ms","konteks_permintaan"]:
                if field in data:
                    setattr(t, field, data[field])
            t.save()
            return JsonResponse({"message": "success"})
        except ModelTransaction.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def delete_transaction_api(request, transaction_id):
    if request.method == "DELETE":
        try:
            ModelTransaction.objects.get(id=transaction_id, project_id=_get_project_id(request)).delete()
            return JsonResponse({"message": "deleted"})
        except ModelTransaction.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
    return JsonResponse({"message": "invalid request"}, status=400)


# ── API: Environment Records ────────────────────────────────────

def _serialize_env(r):
    return {
        "id": r.id, "project_id": r.project_id,
        "timestamp": r.timestamp.isoformat(),
        "cpu_usage": r.cpu_usage, "memory_usage": r.memory_usage,
        "disk_usage": r.disk_usage, "response_time": r.response_time,
        "uptime": r.uptime,
    }


@login_required
def environment_list_api(request):
    pid = _get_project_id(request)
    items = EnvironmentRecord.objects.filter(project_id=pid).order_by("-timestamp")
    return JsonResponse([_serialize_env(r) for r in items], safe=False)


@csrf_exempt
@login_required
def create_environment_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            r = EnvironmentRecord.objects.create(
                project_id=_get_project_id(request),
                cpu_usage=float(data.get("cpu_usage", 0)),
                memory_usage=float(data.get("memory_usage", 0)),
                disk_usage=float(data.get("disk_usage", 0)),
                response_time=int(data.get("response_time", 0)),
                uptime=data.get("uptime", ""),
            )
            return JsonResponse({"message": "success", "id": r.id})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def update_environment_api(request, record_id):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            r = EnvironmentRecord.objects.get(id=record_id, project_id=_get_project_id(request))
            r.cpu_usage = float(data.get("cpu_usage", r.cpu_usage))
            r.memory_usage = float(data.get("memory_usage", r.memory_usage))
            r.disk_usage = float(data.get("disk_usage", r.disk_usage))
            r.response_time = int(data.get("response_time", r.response_time))
            r.uptime = data.get("uptime", r.uptime)
            r.save()
            return JsonResponse({"message": "success"})
        except EnvironmentRecord.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def delete_environment_api(request, record_id):
    if request.method == "DELETE":
        try:
            EnvironmentRecord.objects.get(id=record_id, project_id=_get_project_id(request)).delete()
            return JsonResponse({"message": "deleted"})
        except EnvironmentRecord.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
    return JsonResponse({"message": "invalid request"}, status=400)


# ── API: Performance Records ────────────────────────────────────

def _serialize_perf(r):
    return {
        "id": r.id, "project_id": r.project_id,
        "nama_sistem": r.nama_sistem,
        "tanggal_evaluasi": str(r.tanggal_evaluasi) if r.tanggal_evaluasi else None,
        "akurasi": r.akurasi, "presisi": r.presisi,
        "recall": r.recall, "f1_score": r.f1_score,
        "latency_ms": r.latency_ms, "throughput": r.throughput,
        "error_rate": r.error_rate, "status_sistem": r.status_sistem,
        "catatan": r.catatan, "created_at": r.created_at.isoformat(),
    }


@login_required
def performance_list_api(request):
    pid = _get_project_id(request)
    items = PerformanceRecord.objects.filter(project_id=pid).order_by("-created_at")
    return JsonResponse([_serialize_perf(r) for r in items], safe=False)


@csrf_exempt
@login_required
def create_performance_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            def opt_float(k): v = data.get(k); return float(v) if v is not None else None
            def opt_int(k):   v = data.get(k); return int(v)   if v is not None else None
            r = PerformanceRecord.objects.create(
                project_id=_get_project_id(request),
                nama_sistem=data.get("nama_sistem", ""),
                tanggal_evaluasi=data.get("tanggal_evaluasi") or None,
                akurasi=opt_float("akurasi"), presisi=opt_float("presisi"),
                recall=opt_float("recall"), f1_score=opt_float("f1_score"),
                latency_ms=opt_int("latency_ms"), throughput=opt_float("throughput"),
                error_rate=opt_float("error_rate"),
                status_sistem=data.get("status_sistem", "baik"),
                catatan=data.get("catatan", ""),
            )
            return JsonResponse({"message": "success", "id": r.id})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def update_performance_api(request, record_id):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            def opt_float(k, d): v = data.get(k); return float(v) if v is not None else d
            def opt_int(k, d):   v = data.get(k); return int(v)   if v is not None else d
            r = PerformanceRecord.objects.get(id=record_id, project_id=_get_project_id(request))
            r.nama_sistem      = data.get("nama_sistem", r.nama_sistem)
            r.tanggal_evaluasi = data.get("tanggal_evaluasi") or r.tanggal_evaluasi
            r.akurasi          = opt_float("akurasi", r.akurasi)
            r.presisi          = opt_float("presisi", r.presisi)
            r.recall           = opt_float("recall", r.recall)
            r.f1_score         = opt_float("f1_score", r.f1_score)
            r.latency_ms       = opt_int("latency_ms", r.latency_ms)
            r.throughput       = opt_float("throughput", r.throughput)
            r.error_rate       = opt_float("error_rate", r.error_rate)
            r.status_sistem    = data.get("status_sistem", r.status_sistem)
            r.catatan          = data.get("catatan", r.catatan)
            r.save()
            return JsonResponse({"message": "success"})
        except PerformanceRecord.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
    return JsonResponse({"message": "invalid request"}, status=400)


@csrf_exempt
@login_required
def delete_performance_api(request, record_id):
    if request.method == "DELETE":
        try:
            PerformanceRecord.objects.get(id=record_id, project_id=_get_project_id(request)).delete()
            return JsonResponse({"message": "deleted"})
        except PerformanceRecord.DoesNotExist:
            return JsonResponse({"message": "not found"}, status=404)
    return JsonResponse({"message": "invalid request"}, status=400)
