from django.db import models
import numpy as np
import pickle

from django.conf import settings

class Student(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    roll_number = models.CharField(max_length=20, unique=True)
    department = models.CharField(max_length=100)
    photo = models.ImageField(upload_to='students/photos/')
    
    # Store 128-d embedding as bytes
    face_embedding = models.BinaryField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.roll_number})"

    def set_embedding(self, embedding_array):
        """Helper to save numpy array as bytes"""
        self.face_embedding = pickle.dumps(embedding_array)

    def get_embedding(self):
        """Helper to retrieve numpy array from bytes"""
        if self.face_embedding:
            return pickle.loads(self.face_embedding)
        return None
