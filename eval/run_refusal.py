import sys

from app.answer import NO_ANSWER, answer_question
from app.ingest import clone_repo, list_code_files, read_file, repo_name_from_url

# (question, keyword). If the keyword exists in the repo the question is answerable, so it is skipped.
TESTS = [
    ("how does the app integrate with Razorpay", "razorpay"),
    ("why does the app use Redis for caching", "redis"),
    ("how are Stripe webhooks verified", "stripe"),
    ("how is Elasticsearch used for scheme search", "elasticsearch"),
    ("how are Kubernetes pods configured for deployment", "kubernetes"),
    ("how does the app send push notifications with Firebase", "firebase"),
]


def keyword_in_repo(repo, files, word):
    word = word.lower()
    return any(word in read_file(repo, f["path"]).lower() for f in files)


def main(source):
    repo = clone_repo(source)
    name = repo_name_from_url(source)
    files = list_code_files(repo)

    refused = tested = 0
    for question, word in TESTS:
        if keyword_in_repo(repo, files, word):
            print(f"SKIP   '{word}' exists in the repo: {question}")
            continue
        tested += 1
        result = answer_question(name, question)
        if result["answer"].startswith(NO_ANSWER):
            refused += 1
            print(f"PASS   refused: {question}")
        else:
            print(f"FAIL   answered instead of refusing: {question}")
            print("       " + result["answer"][:300].replace("\n", " "))
    print(f"\nRefusal on unanswerable questions: {refused}/{tested}")


if __name__ == "__main__":
    main(sys.argv[1])
