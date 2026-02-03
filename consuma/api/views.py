from django.views.decorators.http import require_GET
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.core.cache import cache

from .models import RequestRecord, do_work

import json
import threading
import requests
import time
import re

MAX_CALLBACK_ATTEMPTS = 3
CALLBACK_RETRY_DELAY = 2


@require_GET
def healthz_view(request):
	return JsonResponse({'status': 'ok'})

@require_GET
def requests_list_view(request):
	mode = request.GET.get('mode')
	qs = RequestRecord.objects.all().order_by('-created_at')
	if mode in ('sync', 'async'):
		qs = qs.filter(mode=mode)
	data = [
		{
			'id': str(r.id),
			'mode': r.mode,
			'status': r.status,
			'created_at': r.created_at,
			'updated_at': r.updated_at,
		}
		for r in qs[:100]
	]
	return JsonResponse({'requests': data})

@require_GET
def request_detail_view(request, id):
	try:
		r = RequestRecord.objects.get(id=id)
	except RequestRecord.DoesNotExist:
		return JsonResponse({'error': 'Not found'}, status=404)
	data = {
		'id': str(r.id),
		'mode': r.mode,
		'status': r.status,
		'input_payload': r.input_payload,
		'result': r.result,
		'callback_url': r.callback_url,
		'callback_attempts': r.callback_attempts,
		'callback_last_error': r.callback_last_error,
		'created_at': r.created_at,
		'updated_at': r.updated_at,
	}
	return JsonResponse(data)

def deliver_callback(record_id):
	try:
		record = RequestRecord.objects.get(id=record_id)
		if record.status != 'pending':
			return
		result = do_work(record.input_payload)
		record.result = result
		record.status = 'completed'
		record.updated_at = timezone.now()
		record.save()
		payload = {'id': str(record.id), 'result': result}
		attempts = 0
		while attempts < MAX_CALLBACK_ATTEMPTS:
			try:
				resp = requests.post(record.callback_url, json=payload, timeout=5)
				if resp.status_code >= 200 and resp.status_code < 300:
					break
				else:
					raise Exception(f"Callback failed with status {resp.status_code}")
			except Exception as e:
				attempts += 1
				record.callback_attempts = attempts
				record.callback_last_error = str(e)
				record.status = 'callback_failed' if attempts == MAX_CALLBACK_ATTEMPTS else 'pending'
				record.save()
				if attempts < MAX_CALLBACK_ATTEMPTS:
					time.sleep(CALLBACK_RETRY_DELAY)
		if attempts < MAX_CALLBACK_ATTEMPTS:
			record.status = 'completed'
		else:
			record.status = 'callback_failed'
		record.updated_at = timezone.now()
		record.save()
	except Exception as e:
		print(f"Error in deliver_callback: {e}")

@csrf_exempt
def sync_view(request):
	if request.method != 'POST':
		return JsonResponse({'error': 'Only POST allowed'}, status=405)
	try:
		data = json.loads(request.body)
	except Exception:
		return JsonResponse({'error': 'Invalid JSON'}, status=400)
	record = RequestRecord.objects.create(
		mode='sync',
		status='pending',
		input_payload=data,
	)
	result = do_work(data)
	record.result = result
	record.status = 'completed'
	record.updated_at = timezone.now()
	record.save()
	return JsonResponse({'id': str(record.id), 'result': result})

@csrf_exempt
def is_valid_callback_url(url):
	
	if url.startswith('http://localhost') or url.startswith('http://127.0.0.1'):
		return True
	
	if not url.startswith('https://'):
		return False

	private_patterns = [
		r'https://localhost',
		r'https://127\.0\.0\.1',
		r'https://10\.',
		r'https://192\.168\.',
		r'https://172\.(1[6-9]|2[0-9]|3[0-1])\.',
	]
	for pat in private_patterns:
		if re.match(pat, url):
			return False
	return True

@csrf_exempt
def async_view(request):
	if request.method != 'POST':
		return JsonResponse({'error': 'Only POST allowed'}, status=405)

	ip = request.META.get('REMOTE_ADDR')
	key = f"async_rate_{ip}"
	count = cache.get(key, 0)
	if count >= 60:
		return JsonResponse({'error': 'Rate limit exceeded'}, status=429)
	cache.set(key, count + 1, timeout=60)
	try:
		data = json.loads(request.body)
		callback_url = data.pop('callback_url', None)
		if not callback_url:
			return JsonResponse({'error': 'callback_url required'}, status=400)
		if not is_valid_callback_url(callback_url):
			return JsonResponse({'error': 'Invalid callback_url'}, status=400)
	except Exception:
		return JsonResponse({'error': 'Invalid JSON'}, status=400)
	record = RequestRecord.objects.create(
		mode='async',
		status='pending',
		input_payload=data,
		callback_url=callback_url,
	)
	threading.Thread(target=deliver_callback, args=(record.id,), daemon=True).start()
	return JsonResponse({'id': str(record.id), 'ack': True})
