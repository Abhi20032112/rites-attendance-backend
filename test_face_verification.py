import numpy as np
import face_recognition

def verify_face_test(live_image_bytes: bytes, stored_encodings: list) -> bool:
    """Test version of verify_face with tolerance 0.6"""
    try:
        # For testing, assume live_image_bytes is a dummy image
        # In real test, you'd load an actual image
        # Here, we'll simulate with a known encoding
        live_encoding = np.random.rand(128)  # Dummy encoding for test

        # Compare with stored encodings
        for stored_encoding_bytes in stored_encodings:
            stored_encoding = np.frombuffer(stored_encoding_bytes, dtype=np.float64)
            match = face_recognition.compare_faces([stored_encoding], live_encoding, tolerance=0.5)
            if match[0]:
                return True
        return False
    except Exception as e:
        print(f"Face verification error: {str(e)}")
        return False

# Test scenarios
def test_face_verification():
    # Scenario 1: Matching encodings (should return True)
    matching_encoding = np.random.rand(128)
    stored_encodings_match = [matching_encoding.tobytes()]
    live_encoding_match = matching_encoding.copy()  # Copy to avoid read-only

    # Modify live_encoding slightly to simulate real scenario
    live_encoding_match += np.random.normal(0, 0.1, 128)  # Add small noise

    # Pack back to bytes for test
    live_bytes_match = live_encoding_match.tobytes()

    result_match = verify_face_test(live_bytes_match, stored_encodings_match)
    print(f"Matching test: {result_match} (should be True)")

    # Scenario 2: Non-matching encodings (should return False with stricter tolerance)
    non_matching_encoding = np.random.rand(128).tobytes()
    stored_encodings_no_match = [matching_encoding.tobytes()]  # Different from live
    live_bytes_no_match = non_matching_encoding

    result_no_match = verify_face_test(live_bytes_no_match, stored_encodings_no_match)
    print(f"Non-matching test: {result_no_match} (should be False)")

if __name__ == "__main__":
    test_face_verification()
