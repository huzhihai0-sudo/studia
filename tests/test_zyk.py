import unittest
from unittest.mock import MagicMock

from core.util import parse_duration
from zyk.exam_api import ZykExamAPI
from zyk.main import ZykHandler, course_units
from zyk.rules import compute_study_total, is_node_completed, resolve_zyk_rule


class ZykRulesTest(unittest.TestCase):
    def test_rules_and_completion(self):
        self.assertEqual(resolve_zyk_rule("video").strategy, "metadata")
        self.assertEqual(resolve_zyk_rule("audio").strategy, "audio")
        self.assertEqual(resolve_zyk_rule("ppt").strategy, "metadata")
        self.assertEqual(resolve_zyk_rule("富文本").strategy, "instant")
        self.assertEqual(resolve_zyk_rule("作业").action, "answered")
        self.assertFalse(resolve_zyk_rule("未知类型XYZ").known)

        self.assertTrue(is_node_completed({"isStudy": 1}))
        self.assertTrue(is_node_completed({"studentStudyRecord": {"actualNum": 10, "totalNum": 10}}))
        self.assertFalse(is_node_completed({"studentStudyRecord": {"actualNum": 3, "totalNum": 10}}))

    def test_compute_study_total(self):
        node_doc = {"fileType": "ppt", "fileUrl": '{"pageCount": 12}'}
        self.assertEqual(compute_study_total(node_doc, resolve_zyk_rule("ppt"), parse_duration, lambda _: 0), 12)

        node_txt = {"fileType": "富文本"}
        self.assertEqual(compute_study_total(node_txt, resolve_zyk_rule("富文本"), parse_duration, lambda _: 0), 1)

    def test_course_units_and_handler(self):
        client = MagicMock()
        client.study_module_list.return_value = [{"id": "m1", "name": "第一章", "parentId": 0}]
        client.study_list.side_effect = lambda info_id, parent_id, level=1: (
            [
                {"id": "c1", "name": "子章节", "fileType": "章节"},
                {"id": "n3", "name": "第三节 图文", "fileType": "图文", "isStudy": 1},
            ]
            if parent_id == "m1" and level == 1
            else [
                {"id": "n1", "name": "第一节 视频", "fileType": "video", "fileUrl": '{"duration": 10}'},
                {"id": "n2", "name": "第二节 作业", "fileType": "作业"},
            ]
            if parent_id == "c1" and level == 2
            else []
        )
        client.study_record.return_value = {"code": 200, "msg": "操作成功"}

        course = {"id": "ci1", "courseInfoId": "ci1", "courseId": "c1", "courseName": "测试资源库课程"}
        chapters = course_units(client, course)
        self.assertEqual(len(chapters), 1)
        self.assertEqual([u["id"] for u in chapters[0]["units"]], ["n1", "n3"])
        self.assertEqual(chapters[0]["units"][0]["state"], "queued")
        self.assertEqual(chapters[0]["units"][1]["state"], "done")

        client.user_id = "u1"
        handler = ZykHandler(client=client, course_rows=[course])
        self.assertEqual(handler.findings, [])
        client.study_record.assert_called_once_with(
            course_info_id="ci1",
            source_id="n1",
            parent_id="m1",
            study_time=10,
            actual_num=10,
            last_num=10,
            total_num=10,
            record_id=None,
            student_id="u1",
        )

    def test_exam_api(self):
        client = MagicMock(user_id="u1", access_token="tok", default_base_url="https://zyk.icve.com.cn/prod-api")
        session = MagicMock()
        api = ZykExamAPI(client, session=session)

        resp_list = MagicMock(status_code=200)
        resp_list.json.return_value = {"code": 200, "rows": [{"id": "e2", "name": "第二次作业"}, {"id": "e1", "name": "第一次作业"}]}
        session.request.return_value = resp_list
        items = api.catalog({"id": "ci1", "courseId": "c1"}, 1)
        self.assertEqual([x["id"] for x in items], ["e1", "e2"])

        resp_paper = MagicMock(status_code=200)
        resp_paper.json.return_value = {
            "questions": [{"id": "q1", "typeId": 4, "typeName": "判断题"}],
            "taskExamRecord": {"id": "tr1"},
        }
        session.request.return_value = resp_paper
        paper = api.paper("e1")
        self.assertEqual(paper["taskExamRecord"]["id"], "tr1")
        self.assertEqual(paper["questions"][0]["typeId"], 3)


if __name__ == "__main__":
    unittest.main()
