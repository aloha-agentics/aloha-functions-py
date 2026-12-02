import json
import os
import unittest
from unittest import skipIf

import azure.functions as func

from enqueue_post_blog_enrollments.__init__ import main as enqueue_post_blog_enrollments
from post_blog.__init__ import main as post_blog

class MyTestCase(unittest.TestCase):
    @skipIf(condition=False,reason="")
    def test_queuing(self):
        tr = func.timer.TimerRequest()
        enqueue_post_blog_enrollments(tr)
        self.assertEqual(True, False)  # add assertion here

    @skipIf(condition=True, reason="")
    def test_post_blog(self):
        client_id = os.environ.get('ALOHA_TEST_BLOG_CLIENT_ID')
        enrollment_id = os.environ.get('ALOHA_TEST_BLOG_ENROLLMENT_ID')
        message = json.dumps({"client_id": client_id,
                              "enrollment_id": enrollment_id
                              })

        encoded_message = message.encode("utf-8")
        qm = func.QueueMessage(id = "", body = encoded_message)
        post_blog(qm)
        self.assertEqual(True, False)  # add assertion here

if __name__ == '__main__':
    unittest.main()
