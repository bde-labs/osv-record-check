import pathlib
import unittest

from osv_record_check.cli import decide, parse_record, run

SAMPLES_DIR = pathlib.Path(__file__).resolve().parents[1] / "samples"
MINIMAL = b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z"}'


def _run_bytes(data: bytes):
    out_lines = []
    err_lines = []
    status = run(["osv-record-check", "record.json"], lambda _: data, out_lines.append, err_lines.append)
    return status, "".join(out_lines), "".join(err_lines)


NAMED_BYTE_CASES = [
    ("minimal_ok", MINIMAL, 0, "ok\n", ""),
    ("whitespace_ok", b" \n\t" + MINIMAL + b"\n", 0, "ok\n", ""),
    ("cr_whitespace_ok", b"\r" + MINIMAL + b"\r", 0, "ok\n", ""),
    ("trailing_nbsp", MINIMAL + "\u00a0".encode("utf-8"), 2, "fail: not-json\n", ""),
    ("empty_file", b"", 2, "fail: not-json\n", ""),
    ("plain_text", b"not json", 2, "fail: not-json\n", ""),
    ("array_top", b"[]", 2, "fail: not-json\n", ""),
    ("null_top", b"null", 2, "fail: not-json\n", ""),
    ("string_top", b'"x"', 2, "fail: not-json\n", ""),
    ("number_top", b"1", 2, "fail: not-json\n", ""),
    ("true_top", b"true", 2, "fail: not-json\n", ""),
    ("trailing_data", MINIMAL + b" {}", 2, "fail: not-json\n", ""),
    ("trailing_comma", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z",}', 2, "fail: not-json\n", ""),
    ("duplicate_id", b'{"id":"OSV-2024-0001","id":"OSV-2024-0002","modified":"2020-01-02T03:04:05Z"}', 2, "fail: not-json\n", ""),
    ("duplicate_nested", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","database_specific":{"a":1,"a":2}}', 2, "fail: not-json\n", ""),
    ("bad_utf8", b"\xff", 2, "fail: not-json\n", ""),
    ("bom", b"\xef\xbb\xbf" + MINIMAL, 2, "fail: not-json\n", ""),
    ("missing_id", b'{"modified":"2020-01-02T03:04:05Z"}', 1, "fail: missing-id\n", ""),
    ("bad_id_empty", b'{"id":"","modified":"2020-01-02T03:04:05Z"}', 1, "fail: bad-id\n", ""),
    ("bad_id_space", b'{"id":"A B","modified":"2020-01-02T03:04:05Z"}', 1, "fail: bad-id\n", ""),
    ("bad_id_slash", b'{"id":"A/B","modified":"2020-01-02T03:04:05Z"}', 1, "fail: bad-id\n", ""),
    ("id_colon", b'{"id":"A:B","modified":"2020-01-02T03:04:05Z"}', 0, "ok\n", ""),
    ("id_without_known_prefix", b'{"id":"hello","modified":"2020-01-02T03:04:05Z"}', 0, "ok\n", ""),
    ("missing_modified", b'{"id":"OSV-2024-0001"}', 1, "fail: missing-modified\n", ""),
    ("bad_modified_offset", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05+00:00"}', 1, "fail: bad-modified\n", ""),
    ("bad_modified_lower_z", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05z"}', 1, "fail: bad-modified\n", ""),
    ("bad_modified_trailing_space", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z "}', 1, "fail: bad-modified\n", ""),
    ("bad_modified_prefix_junk", b'{"id":"OSV-2024-0001","modified":"X2020-01-02T03:04:05Z"}', 1, "fail: bad-modified\n", ""),
    ("modified_fraction", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05.123Z"}', 0, "ok\n", ""),
    ("modified_month_99", b'{"id":"OSV-2024-0001","modified":"2020-99-99T99:99:99Z"}', 0, "ok\n", ""),
    ("modified_second_60", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:60Z"}', 0, "ok\n", ""),
    ("missing_schema_version", MINIMAL, 0, "ok\n", ""),
    ("schema_version_v_prefix", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","schema_version":"v1.9.3"}', 0, "ok\n", ""),
    ("schema_version_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","schema_version":""}', 0, "ok\n", ""),
    ("schema_version_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","schema_version":null}', 1, "fail: bad-schema-version\n", ""),
    ("schema_version_number", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","schema_version":1}', 1, "fail: bad-schema-version\n", ""),
    ("published_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","published":"2020-01-01T00:00:00Z"}', 0, "ok\n", ""),
    ("published_missing", MINIMAL, 0, "ok\n", ""),
    ("bad_published", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","published":"2020-01-01"}', 1, "fail: bad-published\n", ""),
    ("withdrawn_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","withdrawn":"2020-02-01T00:00:00.5Z"}', 0, "ok\n", ""),
    ("bad_withdrawn", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","withdrawn":"yesterday"}', 1, "fail: bad-withdrawn\n", ""),
    ("aliases_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","aliases":null}', 0, "ok\n", ""),
    ("aliases_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","aliases":[]}', 0, "ok\n", ""),
    ("aliases_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","aliases":["CVE-2024-0001","GHSA-aaaa-bbbb-cccc"]}', 0, "ok\n", ""),
    ("bad_aliases_object", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","aliases":{"id":"A"}}', 1, "fail: bad-aliases\n", ""),
    ("bad_alias_space", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","aliases":["BAD ID"]}', 1, "fail: bad-alias\n", ""),
    ("bad_alias_null_item", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","aliases":[null]}', 1, "fail: bad-alias\n", ""),
    ("related_missing", MINIMAL, 0, "ok\n", ""),
    ("related_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","related":["OSV-2024-0002"]}', 0, "ok\n", ""),
    ("bad_related_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","related":null}', 1, "fail: bad-related\n", ""),
    ("bad_related_id", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","related":["A/B"]}', 1, "fail: bad-related-id\n", ""),
    ("upstream_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","upstream":["OSV-2024-0009"]}', 0, "ok\n", ""),
    ("bad_upstream_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","upstream":null}', 1, "fail: bad-upstream\n", ""),
    ("bad_upstream_id", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","upstream":["A B"]}', 1, "fail: bad-upstream-id\n", ""),
    ("unknown_key", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","extra":1}', 1, "fail: unknown-key\n", ""),
    ("affected_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":null}', 0, "ok\n", ""),
    ("affected_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[]}', 0, "ok\n", ""),
    ("bad_affected_object", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":{}}', 1, "fail: bad-affected\n", ""),
    ("bad_affected_item", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":["x"]}', 1, "fail: bad-affected-item\n", ""),
    ("package_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"PyPI","name":"example-widget"}}]}', 0, "ok\n", ""),
    ("package_empty_strings", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"","name":""}}]}', 0, "ok\n", ""),
    ("package_star_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"PyPI","name":"*"}}]}', 0, "ok\n", ""),
    ("unknown_ecosystem", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"NotARealEcosystem","name":"example-widget"}}]}', 0, "ok\n", ""),
    ("ecosystem_suffix", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"Alpine:v3.16","name":"example"}}]}', 0, "ok\n", ""),
    ("package_missing_ecosystem", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"name":"example-widget"}}]}', 1, "fail: package-missing-ecosystem\n", ""),
    ("package_bad_ecosystem", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":1,"name":"example-widget"}}]}', 1, "fail: package-bad-ecosystem\n", ""),
    ("package_missing_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"PyPI"}}]}', 1, "fail: package-missing-name\n", ""),
    ("package_bad_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"PyPI","name":null}}]}', 1, "fail: package-bad-name\n", ""),
    ("bad_package_array", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":[]}]}', 1, "fail: bad-package\n", ""),
    ("package_absent", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{}]}', 0, "ok\n", ""),
    ("ranges_absent", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"package":{"ecosystem":"PyPI","name":"example-widget"}}]}', 0, "ok\n", ""),
    ("ranges_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[]}]}', 0, "ok\n", ""),
    ("bad_ranges", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":{}}]}', 1, "fail: bad-ranges\n", ""),
    ("bad_range_string", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":["SEMVER"]}]}', 1, "fail: bad-range\n", ""),
    ("missing_type", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"events":[{"introduced":"0"}]}]}]}', 1, "fail: missing-type\n", ""),
    ("range_bad_type", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"git","events":[{"introduced":"0"}]}]}]}', 1, "fail: range-bad-type\n", ""),
    ("semver_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"fixed":"1.2.3"}]}]}]}', 0, "ok\n", ""),
    ("ecosystem_range_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"ECOSYSTEM","events":[{"introduced":"1.0"},{"last_affected":"1.1"}]}]}]}', 0, "ok\n", ""),
    ("semver_empty_event_string", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":""}]}]}]}', 0, "ok\n", ""),
    ("semver_repo_ignored", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","repo":1,"events":[{"introduced":"0"}]}]}]}', 0, "ok\n", ""),
    ("missing_events", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER"}]}]}', 1, "fail: missing-events\n", ""),
    ("bad_events_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":null}]}]}', 1, "fail: bad-events\n", ""),
    ("events_missing_introduced", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"fixed":"1.0.0"}]}]}]}', 1, "fail: events-missing-introduced\n", ""),
    ("event_keys_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{}]}]}]}', 1, "fail: event-keys\n", ""),
    ("event_keys_two", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"1.0.0","fixed":"1.0.2"}]}]}]}', 1, "fail: event-keys\n", ""),
    ("event_only_extra_key", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"note":"x"}]}]}]}', 1, "fail: event-keys\n", ""),
    ("event_extra_key", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"1.0.0","note":"x"}]}]}]}', 0, "ok\n", ""),
    ("event_bad_value", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":1}]}]}]}', 1, "fail: event-bad-value\n", ""),
    ("bad_event_string", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":["introduced"]}]}]}', 1, "fail: bad-event\n", ""),
    ("two_introduced", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"introduced":"1.0.0"}]}]}]}', 0, "ok\n", ""),
    ("unsorted_events", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"fixed":"2.0.0"},{"introduced":"0"}]}]}]}', 0, "ok\n", ""),
    ("fixed_only_with_introduced", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"fixed":"1.2.3"}]}]}]}', 0, "ok\n", ""),
    ("last_affected_only", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"last_affected":"1.2.2"}]}]}]}', 0, "ok\n", ""),
    ("events_fixed_and_last_affected", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"fixed":"1.2.3"},{"last_affected":"1.2.2"}]}]}]}', 1, "fail: events-fixed-and-last-affected\n", ""),
    ("fixed_and_last_different_ranges", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"fixed":"1.2.3"}]},{"type":"ECOSYSTEM","events":[{"introduced":"0"},{"last_affected":"9"}]}]}]}', 0, "ok\n", ""),
    ("git_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"https://example.invalid/demo/widget","events":[{"introduced":"0"},{"fixed":"0123456789abcdef0123456789abcdef01234567"}]}]}]}', 0, "ok\n", ""),
    ("git_hash_64", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r","events":[{"introduced":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}]}]}]}', 0, "ok\n", ""),
    ("git_zero", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r","events":[{"introduced":"0"}]}]}]}', 0, "ok\n", ""),
    ("git_missing_repo", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","events":[{"introduced":"0"}]}]}]}', 1, "fail: git-missing-repo\n", ""),
    ("git_bad_repo", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":null,"events":[{"introduced":"0"}]}]}]}', 1, "fail: git-bad-repo\n", ""),
    ("git_repo_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"","events":[{"introduced":"0"}]}]}]}', 0, "ok\n", ""),
    ("git_bad_hash", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r","events":[{"introduced":"zz"}]}]}]}', 1, "fail: git-bad-hash\n", ""),
    ("git_hash_upper", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r","events":[{"introduced":"0123456789ABCDEF0123456789ABCDEF01234567"}]}]}]}', 1, "fail: git-bad-hash\n", ""),
    ("git_hash_short", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r","events":[{"introduced":"0123456789abcdef"}]}]}]}', 1, "fail: git-bad-hash\n", ""),
    ("git_limit_star", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r","events":[{"introduced":"0"},{"limit":"*"}]}]}]}', 1, "fail: git-bad-hash\n", ""),
    ("git_missing_events", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT","repo":"r"}]}]}', 1, "fail: missing-events\n", ""),
    ("severity_absent_package_severity", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"severity":[{"type":"NOPE","score":"nope"}]}]}', 0, "ok\n", ""),
    ("severity_top_package_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":[{"type":"NOPE"}],"affected":[{"severity":null}]}', 0, "ok\n", ""),
    ("severity_top_package_absent", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":null,"affected":[{}]}', 0, "ok\n", ""),
    ("package_severity", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":[],"affected":[{"severity":[]}]}', 1, "fail: package-severity\n", ""),
    ("severity_null_top_blocks_package", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":null,"affected":[{"severity":[]}]}', 1, "fail: package-severity\n", ""),
    ("severity_shape_ignored", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":"nope"}', 0, "ok\n", ""),
    ("affected_null_with_severity", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":[],"affected":null}', 0, "ok\n", ""),
    ("second_affected_bad", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{},{"package":{"ecosystem":"PyPI"}}]}', 1, "fail: package-missing-name\n", ""),
    ("tie_range_over_severity", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","severity":[],"affected":[{"severity":[],"ranges":[{"type":"SEMVER"}]}]}', 1, "fail: missing-events\n", ""),
    ("tie_unknown_over_id", b'{"extra":1}', 1, "fail: unknown-key\n", ""),
    ("tie_id_over_modified", b'{"id":"A B","modified":"nope"}', 1, "fail: bad-id\n", ""),
    ("credits_ok", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{"name":"example-finder","type":"FINDER"}]}', 0, "ok\n", ""),
    ("credits_empty", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[]}', 0, "ok\n", ""),
    ("credit_empty_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{"name":""}]}', 0, "ok\n", ""),
    ("credit_bad_type", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{"name":"example-finder","type":"NOPE"}]}', 0, "ok\n", ""),
    ("unchecked_credit_contact", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{"name":"example-finder","contact":"not-a-list"}]}', 0, "ok\n", ""),
    ("credit_space_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{"name":"a b"}]}', 0, "ok\n", ""),
    ("bad_credits_null", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":null}', 1, "fail: bad-credits\n", ""),
    ("bad_credit_string", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":["Example Finder"]}', 1, "fail: bad-credit\n", ""),
    ("credit_missing_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{}]}', 1, "fail: credit-missing-name\n", ""),
    ("credit_bad_name", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","credits":[{"name":1}]}', 1, "fail: credit-bad-name\n", ""),
    ("unchecked_summary_number", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","summary":1}', 0, "ok\n", ""),
    ("unchecked_references", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","references":"nope"}', 0, "ok\n", ""),
    ("unchecked_database_specific", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","database_specific":[]}', 0, "ok\n", ""),
    ("unchecked_versions", b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"versions":1}]}', 0, "ok\n", ""),
]


class CheckerTests(unittest.TestCase):
    def test_named_byte_cases(self):
        self.assertEqual(len(NAMED_BYTE_CASES), 131)
        for name, data, exit_code, stdout, stderr in NAMED_BYTE_CASES:
            with self.subTest(name=name):
                if exit_code == 2:
                    with self.assertRaises(ValueError):
                        parse_record(data)
                else:
                    obj = parse_record(data)
                    expected_code = None if exit_code == 0 else stdout.removeprefix("fail: ").rstrip("\n")
                    self.assertEqual(decide(obj), expected_code)
                self.assertEqual(_run_bytes(data), (exit_code, stdout, stderr))

    def test_named_samples(self):
        cases = [
            ("clean_sample", (SAMPLES_DIR / "clean.json").read_bytes(), 0, "ok\n", ""),
            ("bad_sample", (SAMPLES_DIR / "bad.json").read_bytes(), 1, "fail: events-fixed-and-last-affected\n", ""),
        ]
        for name, data, exit_code, stdout, stderr in cases:
            with self.subTest(name=name):
                obj = parse_record(data)
                expected_code = None if exit_code == 0 else stdout.removeprefix("fail: ").rstrip("\n")
                self.assertEqual(decide(obj), expected_code)
                self.assertEqual(_run_bytes(data), (exit_code, stdout, stderr))

    def test_named_cli_io_cases(self):
        def unreadable(_):
            raise OSError("unreadable")

        cases = [
            ("no_args", ["osv-record-check"], (2, "", "usage: osv-record-check FILE\n")),
            ("two_args", ["osv-record-check", "a", "b"], (2, "", "usage: osv-record-check FILE\n")),
            ("missing_file", ["osv-record-check", "missing.json"], (2, "fail: unreadable\n", "")),
            ("directory", ["osv-record-check", "."], (2, "fail: unreadable\n", "")),
        ]
        for name, argv, expected in cases:
            with self.subTest(name=name):
                out_lines = []
                err_lines = []
                status = run(argv, unreadable, out_lines.append, err_lines.append)
                self.assertEqual((status, "".join(out_lines), "".join(err_lines)), expected)

    def test_large_json_integers(self):
        for sign in (b"", b"-"):
            data = (
                b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","summary":'
                + sign
                + b"9" * 5000
                + b"}"
            )
            with self.subTest(sign=sign):
                obj = parse_record(data)
                self.assertIsInstance(obj["summary"], int)
                self.assertIsNone(decide(obj))
                self.assertEqual(_run_bytes(data), (0, "ok\n", ""))

    def test_deeply_nested_unchecked_json(self):
        depth = 1500
        nested_arrays = (
            b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","summary":'
            + b"[" * depth
            + b"]" * depth
            + b"}"
        )
        nested_objects = (
            b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","database_specific":'
            + b'{"a":' * depth
            + b"1"
            + b"}" * depth
            + b"}"
        )
        for label, data in (("arrays", nested_arrays), ("objects", nested_objects)):
            with self.subTest(label=label):
                obj = parse_record(data)
                self.assertIsNone(decide(obj))
                self.assertEqual(_run_bytes(data), (0, "ok\n", ""))

    def test_deeply_nested_duplicate_key_and_invalid_json(self):
        depth = 1200
        deep_dup = (
            b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","database_specific":'
            + b'{"a":' * depth
            + b'{"k":1,"k":2}'
            + b"}" * depth
            + b"}"
        )
        deep_unclosed = (
            b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","summary":'
            + b"[" * depth
        )
        bad_inputs = [
            ("deep_duplicate_key", deep_dup),
            ("deep_unclosed", deep_unclosed),
            ("leading_zero", b'{"id":"A","modified":"2020-01-02T03:04:05Z","summary":01}'),
            ("array_trailing_comma", b'{"id":"A","modified":"2020-01-02T03:04:05Z","summary":[1,]}'),
            ("nan_constant", b'{"id":"A","modified":"2020-01-02T03:04:05Z","summary":NaN}'),
            ("inf_constant", b'{"id":"A","modified":"2020-01-02T03:04:05Z","summary":Infinity}'),
            ("control_char_in_string", b'{"id":"A","modified":"2020-01-02T03:04:05Z","summary":"a\nb"}'),
            ("utf16_bom", b'\xff\xfe{\x00}\x00'),
            ("form_feed_ws", b'\x0c' + MINIMAL),
            ("extra_brace", MINIMAL + b"}"),
        ]
        for label, data in bad_inputs:
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    parse_record(data)
                self.assertEqual(_run_bytes(data), (2, "fail: not-json\n", ""))

    def test_git_missing_repo_precedes_missing_events(self):
        data = b'{"id":"OSV-2024-0001","modified":"2020-01-02T03:04:05Z","affected":[{"ranges":[{"type":"GIT"}]}]}'
        self.assertEqual(_run_bytes(data), (1, "fail: git-missing-repo\n", ""))
