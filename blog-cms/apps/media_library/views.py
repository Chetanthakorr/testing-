"""Media Library views"""
import os
import logging
import shutil
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.contrib import messages
from django.core.paginator import Paginator
from .models import MediaFile
from .forms import ImagePairForm


@login_required
def media_list(request):
    q = request.GET.get('q', '')
    qs = MediaFile.objects.select_related('preview_image').all()
    role = request.GET.get('role', '')
    if role in dict(MediaFile.ROLE_CHOICES):
        qs = qs.filter(role=role)
    if q:
        qs = qs.filter(filename__icontains=q)
    paginator = Paginator(qs, 24)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'cms/media/list.html', {'media_files': page, 'q': q, 'role': role, 'roles': MediaFile.ROLE_CHOICES})


@login_required
def media_upload(request):
    form = ImagePairForm(request.POST or None, request.FILES or None)
    if request.method == 'POST':
        if form.is_valid():
            stored_files, site_files = [], []
            try:
                with transaction.atomic():
                    pair = {}
                    destination = Path(settings.CONGOPRIME_SITE_ROOT) / 'images' / 'blog'
                    destination.mkdir(parents=True, exist_ok=True)
                    for role in ('main', 'preview'):
                        uploaded = form.cleaned_data[role + '_image']
                        media = MediaFile(role=role, alt_text=form.cleaned_data[role + '_alt_text'],
                                          caption=form.cleaned_data['caption'], file_size=uploaded.size,
                                          mime_type=uploaded.content_type, uploaded_by=request.user)
                        media.file.save(uploaded.name, uploaded, save=False)
                        stored_files.append((media.file.storage, media.file.name))
                        media.filename = Path(media.file.name).name
                        media.save()
                        target = destination / media.filename
                        with media.file.open('rb') as source, target.open('xb') as output:
                            site_files.append(target)
                            shutil.copyfileobj(source, output)
                        pair[role] = media
                    pair['main'].preview_image = pair['preview']
                    pair['main'].save(update_fields=['preview_image'])
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'id': pair['main'].pk, 'preview_id': pair['preview'].pk,
                                         'url': pair['main'].url, 'preview_url': pair['preview'].url})
                messages.success(request, 'Both images uploaded. Select the main image in your blog editor; its preview image is linked automatically.')
                return redirect('media_library:detail', pk=pair['main'].pk)
            except Exception:
                logging.getLogger(__name__).exception('Image pair upload failed')
                for storage, name in stored_files:
                    try:
                        storage.delete(name)
                    except OSError:
                        logging.getLogger(__name__).exception('Could not clean uploaded file')
                for path in site_files:
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        logging.getLogger(__name__).exception('Could not clean site image')
                form.add_error(None, 'The images could not be saved. Please try again; neither image was added to the library.')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'errors': form.errors.get_json_data()}, status=400)
        return render(request, 'cms/media/upload.html', {'form': form}, status=400)
    return render(request, 'cms/media/upload.html', {'form': form})


@login_required
@require_POST
def media_delete(request, pk):
    media = get_object_or_404(MediaFile, pk=pk)
    if media.featured_articles.exists() or media.og_articles.exists() or media.main_images.exists():
        messages.error(request, 'This image is linked to an article or image pair and cannot be deleted.')
        return redirect('media_library:detail', pk=pk)
    filename = media.filename
    try:
        if media.file and os.path.exists(media.file.path):
            os.remove(media.file.path)
    except Exception:
        pass
    media.delete()
    messages.success(request, f'Deleted: {filename}')
    return redirect('media_library:list')


@login_required
def media_detail(request, pk):
    media = get_object_or_404(MediaFile, pk=pk)
    if request.method == 'POST':
        media.alt_text = request.POST.get('alt_text', media.alt_text)
        media.caption = request.POST.get('caption', media.caption)
        media.save()
        messages.success(request, 'Media updated.')
    return render(request, 'cms/media/detail.html', {'media': media})
