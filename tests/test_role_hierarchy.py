import unittest

from nexus_permissions import can_remove_internal_role


ROLE_ORDER = ["owner", "deputy", "admin", "supervisor", "assistant", "observer"]


class InternalRoleRemovalTests(unittest.TestCase):
    def test_real_group_owner_can_remove_an_internal_owner_role(self):
        self.assertTrue(
            can_remove_internal_role(
                "owner", "owner", ROLE_ORDER, actor_is_group_owner=True
            )
        )

    def test_group_owner_can_manage_other_internal_ranks(self):
        self.assertTrue(
            can_remove_internal_role(
                "owner", "deputy", ROLE_ORDER, actor_is_group_owner=True
            )
        )

    def test_deputy_cannot_remove_equal_or_higher_role(self):
        self.assertFalse(can_remove_internal_role("deputy", "owner", ROLE_ORDER))
        self.assertFalse(can_remove_internal_role("deputy", "deputy", ROLE_ORDER))

    def test_lower_rank_can_remove_only_a_lower_role(self):
        self.assertTrue(can_remove_internal_role("deputy", "admin", ROLE_ORDER))
        self.assertFalse(can_remove_internal_role("admin", "deputy", ROLE_ORDER))

    def test_unknown_actor_role_is_denied(self):
        self.assertFalse(can_remove_internal_role("unknown", "observer", ROLE_ORDER))


if __name__ == "__main__":
    unittest.main()
