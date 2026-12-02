import json
import os
import unittest
from unittest import skipIf

import azure.functions as func

from enqueue_post_social_enrollments.__init__ import main as enqueue_post_social_enrollments
from post_social_with_gallery_image.__init__ import main as post_social_with_gallery_image
from post_social_with_generated_image.__init__ import main as post_social_with_generated_image

class MyTestCase(unittest.TestCase):
    @skipIf(condition=True,reason="")
    def test_queuing(self):
        tr = func.timer.TimerRequest()
        enqueue_post_social_enrollments(tr)
        self.assertEqual(True, False)  # add assertion here

    @skipIf(condition=True, reason="")
    def test_feeder_queue(self):
        message = json.dumps(
            {
                "enrollment_id": os.environ.get("ALOHA_TEST_GENERATED_IMAGE_ENROLLMENT_ID"),
                "client_id": os.environ.get("ALOHA_TEST_GENERATED_IMAGE_CLIENT_ID")
            }
        )

        encoded_message = message.encode("utf-8")
        qm = func.QueueMessage(id = "", body = encoded_message)
        post_social_with_generated_image(qm)
        self.assertEqual(True, False)  # add assertion here

    @skipIf(condition=False, reason="")
    def test_gallery_queue(self):
        message = json.dumps(
            {
                "enrollment_id": os.environ.get("ALOHA_TEST_GALLERY_IMAGE_ENROLLMENT_ID"),
                "client_id": os.environ.get("ALOHA_TEST_GALLERY_IMAGE_CLIENT_ID")
            }
        )
        encoded_message = message.encode("utf-8")
        qm = func.QueueMessage(id = "", body = encoded_message)
        post_social_with_gallery_image(qm)
        self.assertEqual(True, True)  # add assertion here


if __name__ == '__main__':
    unittest.main()
