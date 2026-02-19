import numpy as np
import os
import json
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image
import tensorflow as tf

# Configure GPU if available
try:
    gpus = tf.config.list_physical_devices('GPU')
    if gpus:
        for gpu in gpus:
            tf.config.experimental.set_memory_growth(gpu, True)
        print(f"GPU acceleration enabled: {len(gpus)} GPU(s) found")
except Exception as e:
    print(f"GPU configuration warning: {e}")

class PredictionPipeline:
    def __init__(self, filename=None):
        self.filename = filename
        self.model_path = os.path.join("model", "model8.keras")  # <- your saved model
        self.class_indices_path = os.path.join("model", "class_indices.json")  # <- class mappings

        # Load trained model (only once when cached)
        self.model = load_model(self.model_path)

        # Load or create class indices
        if os.path.exists(self.class_indices_path):
            with open(self.class_indices_path, "r") as f:
                self.class_indices = json.load(f)
        else:
            # If class_indices.json doesn't exist, create a generic one based on model output
            num_classes = self.model.output_shape[-1]
            self.class_indices = {f"Class_{i}": i for i in range(num_classes)}
            # Save it for future use
            os.makedirs(os.path.dirname(self.class_indices_path), exist_ok=True)
            with open(self.class_indices_path, "w") as f:
                json.dump(self.class_indices, f, indent=2)

        # Reverse mapping {index: class_name}
        self.class_labels = {v: k for k, v in self.class_indices.items()}

    def predict(self, filename=None):
        # Use provided filename or instance filename
        img_path = filename if filename is not None else self.filename
        if img_path is None:
            raise ValueError("No filename provided for prediction")
        
        # Preprocess image
        img = image.load_img(img_path, target_size=(224, 224))
        img_array = image.img_to_array(img)
        img_array = np.expand_dims(img_array, axis=0)
        img_array = img_array / 255.0

        # Predict
        preds = self.model.predict(img_array)
        predicted_class_index = np.argmax(preds, axis=1)[0]
        
        # Check if the predicted class index exists in our mapping
        if predicted_class_index not in self.class_labels:
            # If not, update the class_indices.json with all classes from model
            num_classes = self.model.output_shape[-1]
            self.class_indices = {f"Disease_Class_{i}": i for i in range(num_classes)}
            self.class_labels = {v: k for k, v in self.class_indices.items()}
            # Save the updated mapping
            with open(self.class_indices_path, "w") as f:
                json.dump(self.class_indices, f, indent=2)
        
        predicted_class = self.class_labels.get(predicted_class_index, f"Unknown_Class_{predicted_class_index}")

        # Return prediction + probabilities
        return [{
            "image": predicted_class,
            "probabilities": preds[0].tolist()
        }]
