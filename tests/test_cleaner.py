
from app.scraper.cleaner import clean_html


def test_bootstrap_alert_content():

    html = """
    <html>
        <body>
            <main>

                <h1>Deployments</h1>

                <div class="alert alert-info" role="alert">

                    <h4 class="alert-heading">Note:</h4>

                    Do not manage ReplicaSets owned by a Deployment.
                    Consider opening an issue in the main Kubernetes
                    repository if your use case is not covered below.

                </div>

            </main>
        </body>
    </html>
    """

    document = clean_html(
        html,
        "https://example.com/deployments/"
    )

    notes = [
        block
        for block in document["blocks"]
        if block["type"] == "note"
    ]

    assert len(notes) == 1

    assert notes[0]["label"] == "Note:"

    assert "Do not manage ReplicaSets" in notes[0]["content"]

    assert notes[0]["heading"] == "Deployments"


def test_code_inside_alert():

    html = """
    <html>
        <body>
            <main>

                <h1>Pods</h1>

                <div class="alert alert-warning" role="alert">

                    <h4>Warning:</h4>

                    Do not delete this resource.

                    <pre><code>kubectl get pods
kubectl describe pod nginx</code></pre>

                </div>

            </main>
        </body>
    </html>
    """

    document = clean_html(
        html,
        "https://example.com/pods/"
    )

    notes = [
        block for block in document["blocks"]
        if block["type"] == "note"
    ]

    codes = [
        block for block in document["blocks"]
        if block["type"] == "code"
    ]

    assert len(notes) == 1
    assert notes[0]["label"] == "Warning:"

    assert len(codes) == 1

    assert codes[0]["content"] == (
        "kubectl get pods\nkubectl describe pod nginx"
    )


def test_direct_div_text():

    html = """
    <html>
        <body>
            <main>
                <h1>Pods</h1>

                <div>
                    Kubernetes uses Pods to run containers.
                </div>

            </main>
        </body>
    </html>
    """

    document = clean_html(
        html,
        "https://example.com/pods/"
    )

    paragraphs = [
        block for block in document["blocks"]
        if block["type"] == "paragraph"
    ]

    assert any(
        "Kubernetes uses Pods" in block["content"]
        for block in paragraphs
    )
