# This utility previously handled MinIO uploads. Now it saves files to a local directory and returns the file path.
import os

def upload_to_file_storage(temp_file, file_path):
    # Ensure the reports directory exists
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    # Move the file to the destination
    os.replace(temp_file, file_path)
    # Return the file path (could be a URL if served statically)
    return file_path
