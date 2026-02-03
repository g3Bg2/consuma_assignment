
from django.db import models
import uuid

class RequestRecord(models.Model):
	MODE_CHOICES = [
		("sync", "Sync"),
		("async", "Async"),
	]
	STATUS_CHOICES = [
		("pending", "Pending"),
		("completed", "Completed"),
		("failed", "Failed"),
		("callback_failed", "Callback Failed"),
	]
	id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
	mode = models.CharField(max_length=10, choices=MODE_CHOICES)
	status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
	input_payload = models.JSONField()
	result = models.JSONField(null=True, blank=True)
	callback_url = models.URLField(null=True, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)
	callback_attempts = models.IntegerField(default=0)
	callback_last_error = models.TextField(null=True, blank=True)

	def __str__(self):
		return f"{self.mode} - {self.id} - {self.status}"

def do_work(input_payload):
	if not isinstance(input_payload, dict):
		return {"error": "Invalid input"}
	total = sum(v for v in input_payload.values() if isinstance(v, int))
	return {"sum": total}
