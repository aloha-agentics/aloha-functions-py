import json
import os
import sys

import azure.functions as func


def main(req: func.HttpRequest) -> func.HttpResponse:
    # Check if .python_packages exists
    pkg_path = '.python_packages/lib/site-packages'
    pkg_contents = None
    pkg_path_in_content_path = None
    if os.path.exists(pkg_path):
        pkg_path_found = f"Found {pkg_path}"
        pkg_contents = f"Contents: {os.listdir(pkg_path)}"
        # Add to path if not there
        pkg_path_in_content_path = pkg_path not in sys.path
        #    sys.path.insert(0, os.path.abspath(pkg_path))
        #    print(f"Added {pkg_path} to sys.path")
    else:
        pkg_path_found = False

    try:
        import aloha_api
        api_status1 = f"SUCCESS: Imported aloha_api from {aloha_api.__file__}"

    except Exception as e:
        api_status1 = f"FAILED: Could not import aloha_api: {e}"

    # Now try the import
    try:
        from aloha_api.social_poster_with_generated_image import SocialPosterWithGeneratedImage
        api_status2 = f"SUCCESS: Imported aloha_api.social_poster_with_generated_image from {SocialPosterWithGeneratedImage.__module__}"

    except Exception as e:
        api_status2 = f"FAILED: Could not import aloha_api.social_poster_with_generated_image: {e}"

    # Now try the import
    try:
        from aloha_api.social_poster_with_gallery_image import SocialPosterWithGalleryImage
        api_status3 = f"SUCCESS: Imported aloha_api.social_poster_with_gallery_image from {SocialPosterWithGalleryImage.__module__}"

    except Exception as e:
        api_status3 = f"FAILED: Could not import aloha_api.social_poster_with_gallery_image: {e}"

    # Now try the import
    try:
        from aloha_api.enrollments import Enrollments
        api_status4 = f"SUCCESS: Imported aloha_api.enrollments from {Enrollments.__module__}"

    except Exception as e:
        api_status4 = f"FAILED: Could not import aloha_api.enrollments: {e}"

    try:
        from aloha_api.agentic_enrollment import AgenticEnrollment
        api_status5 = f"SUCCESS: Imported aloha_api.agentic_enrollment from {AgenticEnrollment.__module__}"

    except Exception as e:
        api_status5 = f"FAILED: Could not import aloha_api.agentic_enrollment: {e}"

    info = {
        "v2_model": "working",
        "run_from_package": os.environ.get('WEBSITE_RUN_FROM_PACKAGE', 'not set'),
        "wwwroot_contents": os.listdir('/home/site/wwwroot'),
        "is_readonly": not os.access('/home/site/wwwroot', os.W_OK),
        "api_status1": api_status1,
        "api_status2": api_status2,
        "api_status3": api_status3,
        "api_status4": api_status4,
        "api_status5": api_status5,
        "pkg_path_found": pkg_path_found,
        "pkg_contents": pkg_contents,
        "pkg_path_in_content_path": pkg_path_in_content_path,
        "current_dir": os.getcwd(),
        "directory_contents": os.listdir('.'),
        "path": sys.path
    }

    return func.HttpResponse(
        body=json.dumps(info, indent=2),
        mimetype="application/json"
    )
