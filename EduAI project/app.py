import json
import mimetypes
import os
import random
import smtplib
import ssl
import time
from email.message import EmailMessage
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.error import HTTPError
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = PROJECT_ROOT / "server_secrets.json"
SYLLABUS_STORE_PATH = PROJECT_ROOT / "syllabus_store.json"
OTP_STORE = {}
OTP_TTL_SECONDS = 300
OPENAI_API_URL = "https://api.openai.com/v1/responses"
OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"
VALID_LEVELS = {"UG", "PG", "BTech", "MTech"}
DEFAULT_SYLLABUS = {
    "UG": [
        {"title": "ML Basics", "summary": "Start simple and build confidence.", "topics": ["What is AI and machine learning", "Types of learning", "Training data and features", "Real-world ML examples"], "notes": ["Learn the difference between AI, ML, and deep learning.", "Focus on input, output, and data examples.", "Try explaining each type of learning in your own words."]},
        {"title": "Math Basics", "summary": "Only the math needed to understand ML.", "topics": ["Vectors and matrices", "Basic probability", "Mean and variance", "Reading data trends"], "notes": ["Do not memorize blindly, understand what each value means.", "Practice reading small tables and graphs.", "Keep a short formula sheet for revision."]},
        {"title": "Core Models", "summary": "The first algorithms every beginner should know.", "topics": ["Linear regression", "Logistic regression", "K-nearest neighbors", "Decision trees"], "notes": ["Know when each model is used.", "Learn one simple example for every algorithm.", "Compare regression and classification often."]},
        {"title": "Practice and Mini Projects", "summary": "Use simple datasets and revision tasks.", "topics": ["Model accuracy", "Overfitting basics", "Simple prediction project", "Revision questions"], "notes": ["Practice is where the concepts become clear.", "Use small projects to connect theory with output.", "Keep mistakes written down for revision."]},
    ],
    "PG": [
        {"title": "ML Foundations", "summary": "Stronger theory and better conceptual clarity.", "topics": ["Learning paradigms", "Bias-variance tradeoff", "Data preprocessing", "Feature engineering basics"], "notes": ["Link each concept to model performance.", "Bias-variance is a recurring exam topic.", "Preprocessing quality affects the full pipeline."]},
        {"title": "Mathematics for ML", "summary": "More analytical depth.", "topics": ["Matrix operations", "Probability distributions", "Optimization basics", "Gradient intuition"], "notes": ["Understand matrix shape and meaning.", "Probability helps in uncertainty handling.", "Optimization is about reducing error step by step."]},
        {"title": "Algorithms", "summary": "Build stronger model understanding.", "topics": ["Regression models", "SVM", "Naive Bayes", "Clustering methods"], "notes": ["Study assumptions behind each model.", "Make comparison tables for fast revision.", "Clustering and classification should not be confused."]},
        {"title": "Evaluation and Applications", "summary": "Connect theory to result quality.", "topics": ["Confusion matrix", "Precision and recall", "Cross-validation", "Case-study learning"], "notes": ["Metrics matter more than raw accuracy in many cases.", "Use examples to remember precision and recall.", "Cross-validation improves trust in results."]},
    ],
    "BTech": [
        {"title": "Programming and Data", "summary": "Learn ML with implementation focus.", "topics": ["Python for ML", "NumPy and pandas basics", "Data cleaning", "Visualization basics"], "notes": ["Write code while learning each topic.", "Clean data before training models.", "Use graphs to understand patterns first."]},
        {"title": "Math and Modeling", "summary": "Useful math for coding models.", "topics": ["Linear algebra for ML", "Probability for prediction", "Loss functions", "Gradient descent"], "notes": ["Connect formulas with code output.", "Loss functions explain model learning.", "Gradient descent should be understood visually."]},
        {"title": "ML Algorithms", "summary": "Theory plus coding mindset.", "topics": ["Linear and logistic regression", "Decision tree and random forest", "KNN and SVM", "Clustering and PCA"], "notes": ["Implement each algorithm on a small dataset.", "Compare training time and behavior.", "Note the strengths and limitations of each model."]},
        {"title": "Deployment and Projects", "summary": "Move toward real applications.", "topics": ["Pipeline thinking", "Model evaluation", "Mini app integration", "Project presentation"], "notes": ["Think like a builder, not only a learner.", "Projects show real understanding.", "Keep problem statement, method, and result clear."]},
    ],
    "MTech": [
        {"title": "Advanced Foundations", "summary": "Prepare for deeper study and research use.", "topics": ["Statistical learning view", "Optimization methods", "Generalization concepts", "Advanced feature selection"], "notes": ["Focus on why models generalize.", "Optimization choices affect convergence and accuracy.", "Feature quality often matters more than model complexity."]},
        {"title": "Advanced Algorithms", "summary": "Go beyond beginner models.", "topics": ["Ensemble methods", "Kernel methods", "Dimensionality reduction", "Probabilistic models"], "notes": ["Study when advanced methods outperform simple ones.", "Kernel methods are powerful but need intuition.", "Dimensionality reduction helps both learning and visualization."]},
        {"title": "Model Analysis", "summary": "Interpret, compare, and improve models.", "topics": ["Error analysis", "Hyperparameter tuning", "Model selection strategies", "Experiment design"], "notes": ["Build a disciplined experiment workflow.", "Track each tuning change and its impact.", "Interpretability is important for research and practice."]},
        {"title": "Research and Application", "summary": "Use ML in technical and academic settings.", "topics": ["Reading ML papers", "Problem formulation", "Experimental workflow", "Thesis or capstone direction"], "notes": ["Read papers by focusing on problem, method, and results.", "Good problem formulation improves the full project.", "Keep notes while reading for thesis work."]},
    ],
}
TOPIC_NOTES = {
    "what-is-ai-and-machine-learning": {
        "title": "What is AI and Machine Learning",
        "category": "Foundation",
        "intro": "Artificial Intelligence is the broad field of making systems perform tasks that usually need human intelligence. Machine Learning is a part of AI where systems learn patterns from data instead of being programmed rule by rule.",
        "sections": [
            {
                "heading": "Key idea",
                "points": [
                    "AI is the larger umbrella.",
                    "Machine Learning is one approach inside AI.",
                    "ML learns from examples and improves predictions using data."
                ]
            },
            {
                "heading": "Simple example",
                "points": [
                    "Spam detection uses past emails to learn which new emails are spam.",
                    "Movie recommendation systems learn from user choices.",
                    "Face unlock learns visual patterns in images."
                ]
            },
            {
                "heading": "Why it matters",
                "points": [
                    "It reduces manual rule writing.",
                    "It can improve with more data.",
                    "It is used in healthcare, finance, education, and daily apps."
                ]
            }
        ],
        "revision": [
            "AI is the broad field.",
            "ML is a subset of AI.",
            "ML learns patterns from data."
        ]
    },
    "types-of-learning": {
        "title": "Types of Learning",
        "category": "Foundation",
        "intro": "Machine learning is often grouped by how the system learns from data. The most common types are supervised, unsupervised, and reinforcement learning.",
        "sections": [
            {
                "heading": "Supervised learning",
                "points": [
                    "Training data already has correct answers or labels.",
                    "Used for prediction and classification tasks.",
                    "Examples: house price prediction, spam detection."
                ]
            },
            {
                "heading": "Unsupervised learning",
                "points": [
                    "Training data has no labels.",
                    "The goal is to find hidden patterns or groups.",
                    "Examples: customer segmentation, grouping similar documents."
                ]
            },
            {
                "heading": "Reinforcement learning",
                "points": [
                    "An agent learns by reward and penalty.",
                    "Used where actions affect future outcomes.",
                    "Examples: game playing, robot movement."
                ]
            }
        ],
        "revision": [
            "Supervised uses labeled data.",
            "Unsupervised uses unlabeled data.",
            "Reinforcement learns by reward."
        ]
    },
    "supervised-learning": {
        "title": "Supervised Learning",
        "category": "Core concept",
        "intro": "Supervised learning trains a model using input-output pairs. The model learns a mapping from input features to the correct answer.",
        "sections": [
            {
                "heading": "How it works",
                "points": [
                    "Collect labeled examples.",
                    "Train the model on those examples.",
                    "Use the trained model to predict on new data."
                ]
            },
            {
                "heading": "Common tasks",
                "points": [
                    "Regression predicts a number.",
                    "Classification predicts a category.",
                    "Both use labeled training data."
                ]
            },
            {
                "heading": "Examples",
                "points": [
                    "Predicting exam scores.",
                    "Classifying emails as spam or not spam.",
                    "Predicting product demand."
                ]
            }
        ],
        "revision": [
            "Uses labeled data.",
            "Includes regression and classification.",
            "Learns from correct examples."
        ]
    },
    "unsupervised-learning": {
        "title": "Unsupervised Learning",
        "category": "Core concept",
        "intro": "Unsupervised learning works on unlabeled data. The model tries to find patterns, structure, or groups without known answers.",
        "sections": [
            {
                "heading": "Main goal",
                "points": [
                    "Discover hidden structure in data.",
                    "Group similar items together.",
                    "Reduce complexity in high-dimensional data."
                ]
            },
            {
                "heading": "Common methods",
                "points": [
                    "Clustering such as K-means.",
                    "Dimensionality reduction such as PCA.",
                    "Association pattern discovery."
                ]
            },
            {
                "heading": "Examples",
                "points": [
                    "Grouping customers with similar buying patterns.",
                    "Reducing many features into a smaller set.",
                    "Exploring data before modeling."
                ]
            }
        ],
        "revision": [
            "Uses unlabeled data.",
            "Finds patterns or groups.",
            "Clustering is a major example."
        ]
    },
    "linear-regression": {
        "title": "Linear Regression",
        "category": "Algorithm",
        "intro": "Linear regression predicts a continuous value by fitting a straight-line relationship between input variables and output.",
        "sections": [
            {
                "heading": "Use case",
                "points": [
                    "Used when the output is numeric.",
                    "Examples: price prediction, marks prediction.",
                    "It assumes a roughly linear relationship."
                ]
            },
            {
                "heading": "Core idea",
                "points": [
                    "The model fits the best line through data points.",
                    "The line minimizes prediction error.",
                    "Weights show how strongly inputs affect output."
                ]
            },
            {
                "heading": "Advantages and limits",
                "points": [
                    "Simple and easy to interpret.",
                    "Works well as a baseline model.",
                    "Performs poorly if the real relationship is not linear."
                ]
            }
        ],
        "revision": [
            "Predicts a number.",
            "Best for linear relationships.",
            "Easy to interpret."
        ]
    },
    "logistic-regression": {
        "title": "Logistic Regression",
        "category": "Algorithm",
        "intro": "Logistic regression is used for classification. It predicts the probability that an input belongs to a class.",
        "sections": [
            {
                "heading": "Use case",
                "points": [
                    "Best for yes/no or class-based decisions.",
                    "Examples: pass/fail, spam/not spam.",
                    "Outputs probability, then converts it to a class."
                ]
            },
            {
                "heading": "Core idea",
                "points": [
                    "It uses a sigmoid function to map values between 0 and 1.",
                    "Probabilities are easier to interpret than raw scores.",
                    "Decision threshold decides final class."
                ]
            },
            {
                "heading": "Advantages and limits",
                "points": [
                    "Simple and fast.",
                    "Good baseline for classification.",
                    "Less effective for complex non-linear boundaries."
                ]
            }
        ],
        "revision": [
            "Used for classification.",
            "Outputs probabilities.",
            "Uses the sigmoid function."
        ]
    },
    "decision-trees": {
        "title": "Decision Trees",
        "category": "Algorithm",
        "intro": "A decision tree splits data using simple decision rules. It works like a flowchart where each branch asks a question.",
        "sections": [
            {
                "heading": "How it works",
                "points": [
                    "The model chooses a feature and split point.",
                    "Each split tries to make groups cleaner or more pure.",
                    "The process repeats until a stopping rule is met."
                ]
            },
            {
                "heading": "Why students like it",
                "points": [
                    "Very easy to visualize.",
                    "Rules are human-readable.",
                    "Works for both classification and regression."
                ]
            },
            {
                "heading": "Limitations",
                "points": [
                    "Large trees can overfit.",
                    "Small data changes can alter the tree.",
                    "Needs control methods like pruning or depth limits."
                ]
            }
        ],
        "revision": [
            "Flowchart-like model.",
            "Easy to understand.",
            "Can overfit if too deep."
        ]
    },
    "k-nearest-neighbors": {
        "title": "K-Nearest Neighbors",
        "category": "Algorithm",
        "intro": "KNN predicts by checking the nearest data points to a new example. Similar points are assumed to have similar outputs.",
        "sections": [
            {
                "heading": "Core idea",
                "points": [
                    "Choose a value of K.",
                    "Measure distance from the new point to training points.",
                    "Use nearby points to decide output."
                ]
            },
            {
                "heading": "Why it is useful",
                "points": [
                    "Simple to understand.",
                    "No heavy training step.",
                    "Useful as a beginner-friendly algorithm."
                ]
            },
            {
                "heading": "Limitations",
                "points": [
                    "Can be slow on large datasets.",
                    "Sensitive to feature scaling.",
                    "Choosing K well is important."
                ]
            }
        ],
        "revision": [
            "Uses nearest points.",
            "Distance matters.",
            "Feature scaling is important."
        ]
    },
    "support-vector-machines": {
        "title": "Support Vector Machines",
        "category": "Algorithm",
        "intro": "SVM tries to separate classes by finding the best boundary with the maximum margin between groups.",
        "sections": [
            {
                "heading": "Main idea",
                "points": [
                    "The best decision boundary is the one with maximum separation.",
                    "Support vectors are the important boundary points.",
                    "Margins help improve generalization."
                ]
            },
            {
                "heading": "Strengths",
                "points": [
                    "Works well on many classification tasks.",
                    "Effective in high-dimensional spaces.",
                    "Kernel tricks allow non-linear separation."
                ]
            },
            {
                "heading": "Limitations",
                "points": [
                    "Can be harder to explain to beginners.",
                    "Can be expensive for large datasets.",
                    "Kernel choice affects performance."
                ]
            }
        ],
        "revision": [
            "Finds the best separating boundary.",
            "Support vectors define the margin.",
            "Kernel makes non-linear separation possible."
        ]
    },
    "overfitting-basics": {
        "title": "Overfitting and Underfitting",
        "category": "Evaluation",
        "intro": "Overfitting and underfitting describe two common model problems. One learns too much noise, and the other learns too little pattern.",
        "sections": [
            {
                "heading": "Overfitting",
                "points": [
                    "The model performs very well on training data.",
                    "It performs poorly on new unseen data.",
                    "It memorizes noise instead of learning general patterns."
                ]
            },
            {
                "heading": "Underfitting",
                "points": [
                    "The model is too simple.",
                    "It performs poorly on both training and testing data.",
                    "It fails to capture the true pattern."
                ]
            },
            {
                "heading": "How to reduce them",
                "points": [
                    "Use more data or simpler models for overfitting.",
                    "Use a more expressive model for underfitting.",
                    "Cross-validation and regularization help."
                ]
            }
        ],
        "revision": [
            "Overfitting learns noise.",
            "Underfitting learns too little.",
            "Both reduce prediction quality."
        ]
    },
    "confusion-matrix": {
        "title": "Confusion Matrix",
        "category": "Evaluation",
        "intro": "A confusion matrix is a table used to evaluate classification models. It compares actual results with predicted results.",
        "sections": [
            {
                "heading": "Main parts",
                "points": [
                    "True Positive: predicted positive and actually positive.",
                    "True Negative: predicted negative and actually negative.",
                    "False Positive: predicted positive but actually negative.",
                    "False Negative: predicted negative but actually positive."
                ]
            },
            {
                "heading": "Why it is useful",
                "points": [
                    "Accuracy alone can be misleading.",
                    "It helps calculate precision, recall, and F1-score.",
                    "It shows exactly where the model makes mistakes."
                ]
            },
            {
                "heading": "Use in exams",
                "points": [
                    "Students should know all four terms clearly.",
                    "Confusion matrix often appears with metric questions.",
                    "Examples make it much easier to remember."
                ]
            }
        ],
        "revision": [
            "TP, TN, FP, FN are the four parts.",
            "Used for classification evaluation.",
            "Helps derive other metrics."
        ]
    }
}


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def load_json(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length", "0"))
    raw_body = handler.rfile.read(length) if length else b"{}"
    return json.loads(raw_body.decode("utf-8"))


def cleanup_expired_otps() -> None:
    now = time.time()
    expired_emails = [
        email for email, otp_entry in OTP_STORE.items()
        if otp_entry["expires_at"] <= now
    ]
    for email in expired_emails:
        OTP_STORE.pop(email, None)


def load_local_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}

    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_local_config(config: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def load_syllabus_store() -> dict:
    if not SYLLABUS_STORE_PATH.exists():
        return {}

    try:
        return json.loads(SYLLABUS_STORE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_syllabus_store(store: dict) -> None:
    SYLLABUS_STORE_PATH.write_text(json.dumps(store, indent=2), encoding="utf-8")


def syllabus_key(email: str, level: str) -> str:
    return f"{email.strip().lower()}::{level.strip()}"


def syllabus_payload(level: str, email: str = "") -> dict:
    store = load_syllabus_store()
    custom_entry = store.get(syllabus_key(email, level)) if email else None

    return {
        "level": level,
        "defaultModules": DEFAULT_SYLLABUS[level],
        "customTitle": custom_entry.get("customTitle", "") if custom_entry else "",
        "customText": custom_entry.get("customText", "") if custom_entry else "",
        "usingCustom": bool(custom_entry and custom_entry.get("customText")),
    }


def slugify_topic(text: str) -> str:
    cleaned = "".join(char.lower() if char.isalnum() else "-" for char in text)
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")


def all_syllabus_topics() -> dict:
    topics = {}
    for modules in DEFAULT_SYLLABUS.values():
        for module in modules:
            for topic in module["topics"]:
                topics[slugify_topic(topic)] = topic
    return topics


def generated_topic_note(title: str) -> dict:
    return {
        "title": title,
        "category": "Topic note",
        "intro": f"{title} is an important part of machine learning study. This note gives a clean explanation, learning direction, and revision points for the topic.",
        "definition": f"{title} is a machine learning topic that should be understood through meaning, use case, and practical example.",
        "formula": "Focus on concept, logic, and where this topic is used in ML.",
        "flow": [
            "Learn the meaning",
            "See one example",
            "Connect it to model use",
            "Revise for exam answers"
        ],
        "example": [
            f"Study {title} with one real data example.",
            f"Relate {title} to a prediction, classification, or analysis task."
        ],
        "codeExample": f"# {title}\n# Add your own short code or formula example here\nprint('Study {title}')",
        "advantages": [
            f"Helps build understanding of {title}.",
            "Useful in exams, interviews, and projects."
        ],
        "limitations": [
            "Needs examples for deeper clarity.",
            "Should be revised with comparisons to related topics."
        ],
        "examQuestions": [
            f"Define {title}.",
            f"Explain {title} with one example.",
            f"Write a short note on {title}."
        ],
        "sections": [
            {
                "heading": "What to understand",
                "points": [
                    f"Start with the basic meaning of {title}.",
                    f"Know where {title} is used in machine learning.",
                    f"Relate {title} to examples and model behavior."
                ]
            },
            {
                "heading": "How to study it",
                "points": [
                    "Read the concept first in simple language.",
                    "Connect the topic with one example or use case.",
                    "Revise with short comparison points and definitions."
                ]
            },
            {
                "heading": "Exam focus",
                "points": [
                    f"Write a short definition of {title}.",
                    "Add one useful example.",
                    "Mention why the topic matters in ML workflow."
                ]
            }
        ],
        "revision": [
            f"Know the meaning of {title}.",
            f"Know one example of {title}.",
            f"Know where {title} fits in ML."
        ]
    }


def structured_topic_details(slug: str, title: str) -> dict:
    specific = {
        "linear-regression": {
            "definition": "Linear regression is a supervised learning algorithm used to predict a continuous value by fitting a linear relationship between input and output.",
            "formula": "y = b0 + b1x",
            "flow": ["Take input data", "Fit best line", "Measure error", "Predict continuous output"],
            "example": ["Predicting house price from area.", "Predicting marks from study hours."],
            "codeExample": "from sklearn.linear_model import LinearRegression\n\nmodel = LinearRegression()\nmodel.fit(X_train, y_train)\nprediction = model.predict(X_test)",
            "advantages": ["Simple and easy to interpret.", "Good baseline model."],
            "limitations": ["Assumes linear relationship.", "Sensitive to outliers."],
            "examQuestions": ["What is linear regression?", "Write the equation of linear regression.", "State two advantages of linear regression."]
        },
        "logistic-regression": {
            "definition": "Logistic regression is a classification algorithm that predicts the probability of a data point belonging to a class.",
            "formula": "p = 1 / (1 + e^-z)",
            "flow": ["Take input features", "Compute weighted sum", "Apply sigmoid", "Predict class"],
            "example": ["Spam or not spam.", "Pass or fail prediction."],
            "codeExample": "from sklearn.linear_model import LogisticRegression\n\nmodel = LogisticRegression()\nmodel.fit(X_train, y_train)\nprediction = model.predict(X_test)",
            "advantages": ["Fast and simple.", "Probability output is easy to explain."],
            "limitations": ["Less suitable for complex decision boundaries.", "Needs quality features."],
            "examQuestions": ["What is logistic regression?", "Why is logistic regression used for classification?", "What is the role of the sigmoid function?"]
        },
        "decision-trees": {
            "definition": "A decision tree is a model that splits data using rule-based questions until a final prediction is reached.",
            "formula": "Uses split criteria such as Gini or entropy.",
            "flow": ["Pick best feature", "Split data", "Repeat on child nodes", "Reach final leaf output"],
            "example": ["Loan approval based on income and credit history.", "Student result prediction based on attendance and marks."],
            "codeExample": "from sklearn.tree import DecisionTreeClassifier\n\nmodel = DecisionTreeClassifier(max_depth=4)\nmodel.fit(X_train, y_train)\nprediction = model.predict(X_test)",
            "advantages": ["Easy to visualize.", "Works for classification and regression."],
            "limitations": ["Can overfit.", "Can change with small data changes."],
            "examQuestions": ["What is a decision tree?", "What is entropy in a decision tree?", "Mention one limitation of decision trees."]
        },
        "k-nearest-neighbors": {
            "definition": "KNN predicts output by looking at the nearest training points to a new data point.",
            "formula": "Distance-based method, often Euclidean distance.",
            "flow": ["Choose K", "Measure distances", "Find nearest points", "Predict using neighbors"],
            "example": ["Classifying a flower using nearby flowers.", "Classifying a student profile using similar past students."],
            "codeExample": "from sklearn.neighbors import KNeighborsClassifier\n\nmodel = KNeighborsClassifier(n_neighbors=5)\nmodel.fit(X_train, y_train)\nprediction = model.predict(X_test)",
            "advantages": ["Simple to understand.", "No complex training step."],
            "limitations": ["Slow on large datasets.", "Sensitive to feature scaling."],
            "examQuestions": ["What is KNN?", "How does KNN make predictions?", "Why is feature scaling important in KNN?"]
        },
        "support-vector-machines": {
            "definition": "SVM is a classification method that finds the best separating boundary with maximum margin between classes.",
            "formula": "Decision boundary with maximum margin; kernels support non-linear separation.",
            "flow": ["Map input points", "Find separating boundary", "Maximize margin", "Classify new points"],
            "example": ["Separating spam and non-spam emails.", "Classifying cancer diagnosis categories."],
            "codeExample": "from sklearn.svm import SVC\n\nmodel = SVC(kernel='rbf')\nmodel.fit(X_train, y_train)\nprediction = model.predict(X_test)",
            "advantages": ["Works well in high-dimensional data.", "Strong classification performance."],
            "limitations": ["Can be harder to explain.", "Can be slower on large datasets."],
            "examQuestions": ["What is SVM?", "What is a support vector?", "Why is margin important in SVM?"]
        },
        "confusion-matrix": {
            "definition": "A confusion matrix is a table used to compare predicted classes with actual classes in classification problems.",
            "formula": "Built from TP, TN, FP, FN.",
            "flow": ["Compare actual labels", "Compare predicted labels", "Count TP TN FP FN", "Compute metrics"],
            "example": ["Spam detection evaluation.", "Disease prediction evaluation."],
            "codeExample": "from sklearn.metrics import confusion_matrix\n\ncm = confusion_matrix(y_true, y_pred)\nprint(cm)",
            "advantages": ["Shows exact model mistakes.", "Helps derive precision and recall."],
            "limitations": ["Mostly useful for classification only.", "Can be harder to interpret in multi-class settings."],
            "examQuestions": ["What is a confusion matrix?", "Define TP, TN, FP, FN.", "How is precision derived from confusion matrix values?"]
        }
    }

    generic = {
        "definition": f"{title} is a machine learning topic that should be understood through meaning, use case, and example.",
        "formula": "Revise the core concept or rule connected to this topic.",
        "flow": ["Learn definition", "Understand use", "See example", "Revise key points"],
        "example": [f"Use one simple example to explain {title}."],
        "codeExample": f"# {title}\n# Use this area for a short worked example\nprint('{title}')",
        "advantages": [f"Helps understand {title} clearly.", "Useful for exams and revision."],
        "limitations": ["Needs example-based study.", "Should be compared with related topics."],
        "examQuestions": [f"Define {title}.", f"Explain {title} with an example."]
    }

    return specific.get(slug, generic)


def topic_payload(slug: str) -> dict | None:
    topic = TOPIC_NOTES.get(slug)
    if topic:
        return {"slug": slug, **structured_topic_details(slug, topic["title"]), **topic}

    topic_name = all_syllabus_topics().get(slug)
    if not topic_name:
        return None

    return {"slug": slug, **generated_topic_note(topic_name)}


def get_secret(name: str, default: str = "") -> str:
    env_value = os.getenv(name, "").strip()
    if env_value:
        return env_value

    local_config = load_local_config()
    return str(local_config.get(name, default)).strip()


def smtp_settings() -> dict:
    username = get_secret("EDU_AI_SMTP_USERNAME")
    from_email = get_secret("EDU_AI_FROM_EMAIL")
    host = get_secret("EDU_AI_SMTP_HOST")
    port = get_secret("EDU_AI_SMTP_PORT", "587")

    if username.endswith("@gmail.com"):
        host = host or "smtp.gmail.com"
        port = port or "587"
        from_email = from_email or username

    return {
        "host": host,
        "port": int(port),
        "username": username,
        "password": get_secret("EDU_AI_SMTP_PASSWORD"),
        "from_email": from_email,
        "use_tls": get_secret("EDU_AI_SMTP_USE_TLS", "true").lower() != "false",
    }


def can_send_email() -> bool:
    settings = smtp_settings()
    required_values = [
        settings["host"],
        settings["username"],
        settings["password"],
        settings["from_email"],
    ]
    return all(required_values)


def send_otp_email(recipient_email: str, otp: str) -> None:
    settings = smtp_settings()
    message = EmailMessage()
    message["Subject"] = "Your Edu AI ML OTP"
    message["From"] = settings["from_email"]
    message["To"] = recipient_email
    message.set_content(
        "Welcome to Edu AI ML.\n\n"
        f"Your OTP is: {otp}\n"
        f"This OTP will expire in {OTP_TTL_SECONDS // 60} minutes.\n"
    )

    with smtplib.SMTP(settings["host"], settings["port"], timeout=20) as smtp:
        smtp.ehlo()
        if settings["use_tls"]:
            smtp.starttls()
            smtp.ehlo()
        smtp.login(settings["username"], settings["password"])
        smtp.send_message(message)


def extract_chat_completions_text(response_payload: dict) -> str:
    choices = response_payload.get("choices", [])
    if not choices:
        return ""

    message = choices[0].get("message", {})
    content = message.get("content", "")

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        collected = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text" and item.get("text"):
                collected.append(item["text"])
        return "\n".join(collected).strip()

    return ""


def make_openai_request(payload: dict) -> dict:
    api_key = get_secret("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured on the server.")

    request = Request(
        OPENAI_CHAT_COMPLETIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urlopen(request, context=ssl.create_default_context(), timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenAI API error {exc.code}: {error_body}") from exc


def is_quota_error(error: Exception) -> bool:
    message = str(error).lower()
    return "insufficient_quota" in message or "exceeded your current quota" in message


def generate_chat_response(messages: list, student_level: str | None) -> str:
    configured_model = get_secret("EDU_AI_CHAT_MODEL", "gpt-4.1-mini")
    fallback_model = "gpt-4.1-mini"
    instructions = (
        "You are Edu AI ML, a helpful machine learning tutor for UG, PG, BTech, and MTech students. "
        "Answer clearly, accurately, and in a student-friendly way. When useful, explain step by step. "
        "If the user asks a non-ML question, still answer helpfully. "
        f"Current student level: {student_level or 'not provided'}."
    )

    chat_messages = [
        {
            "role": "system",
            "content": instructions,
        }
    ]
    for message in messages[-12:]:
        role = "assistant" if message.get("role") == "assistant" else "user"
        content = str(message.get("content", "")).strip()
        if not content:
            continue
        chat_messages.append({
            "role": role,
            "content": content,
        })

    if len(chat_messages) == 1:
        raise RuntimeError("No chat message was provided.")

    payload = {
        "model": configured_model,
        "messages": chat_messages,
    }

    try:
        response_payload = make_openai_request(payload)
    except RuntimeError as exc:
        if configured_model != fallback_model:
            payload["model"] = fallback_model
            response_payload = make_openai_request(payload)
        else:
            raise exc

    answer = extract_chat_completions_text(response_payload)
    if not answer:
        raise RuntimeError("The model did not return readable text.")
    return answer


FALLBACK_OBJECTIVE_BANK = {
    "linear-regression": [
        {
            "question": "Which type of output is usually predicted by linear regression?",
            "options": ["A continuous numeric value", "A class label only", "A cluster id", "A sequence of words"],
            "answer": "A continuous numeric value",
        },
        {
            "question": "What does the slope in a simple linear regression model represent?",
            "options": ["Change in output for one-unit change in input", "Number of training samples", "Classification boundary width", "Distance between clusters"],
            "answer": "Change in output for one-unit change in input",
        },
        {
            "question": "Which evaluation metric is commonly used for linear regression?",
            "options": ["Mean Squared Error", "Accuracy only", "F1-score only", "Support count"],
            "answer": "Mean Squared Error",
        },
    ],
    "logistic-regression": [
        {
            "question": "Why is logistic regression mainly used in classification problems?",
            "options": ["It predicts class probabilities between 0 and 1", "It always finds clusters", "It removes all irrelevant features", "It works only on images"],
            "answer": "It predicts class probabilities between 0 and 1",
        },
        {
            "question": "Which function is central to logistic regression?",
            "options": ["Sigmoid function", "ReLU function", "Entropy function only", "Softmax tree"],
            "answer": "Sigmoid function",
        },
        {
            "question": "A model that predicts pass or fail is an example of:",
            "options": ["Binary classification", "Regression", "Clustering", "Dimensionality reduction"],
            "answer": "Binary classification",
        },
    ],
    "decision-trees": [
        {
            "question": "A decision tree is best described as:",
            "options": ["A rule-based flow of splits", "A distance-based classifier only", "A linear equation", "A random data table"],
            "answer": "A rule-based flow of splits",
        },
        {
            "question": "Which quantity is commonly used to choose a split in a decision tree?",
            "options": ["Entropy or Gini index", "Euclidean norm only", "Learning rate", "Epoch count"],
            "answer": "Entropy or Gini index",
        },
        {
            "question": "What is a common weakness of deep decision trees?",
            "options": ["Overfitting", "No interpretability", "Inability to classify", "Need for labeled data disappears"],
            "answer": "Overfitting",
        },
    ],
    "k-nearest-neighbors": [
        {
            "question": "KNN makes predictions using:",
            "options": ["Nearby training examples", "Only random guesses", "A fixed regression line", "Backpropagation"],
            "answer": "Nearby training examples",
        },
        {
            "question": "Why is feature scaling important in KNN?",
            "options": ["Because distance calculations can be dominated by large-value features", "Because KNN works only with normalized text", "Because scaling removes labels", "Because it converts classification into regression"],
            "answer": "Because distance calculations can be dominated by large-value features",
        },
        {
            "question": "What does K represent in KNN?",
            "options": ["Number of nearest neighbors considered", "Number of classes in the dataset", "Kernel dimension", "Training accuracy"],
            "answer": "Number of nearest neighbors considered",
        },
    ],
    "support-vector-machines": [
        {
            "question": "The main goal of SVM is to find:",
            "options": ["A separating hyperplane with maximum margin", "The deepest tree", "The average label", "The nearest centroid only"],
            "answer": "A separating hyperplane with maximum margin",
        },
        {
            "question": "What are support vectors?",
            "options": ["Data points closest to the decision boundary", "Hidden layers in a neural network", "Randomly selected features", "Only wrongly classified points"],
            "answer": "Data points closest to the decision boundary",
        },
        {
            "question": "Why are kernels used in SVM?",
            "options": ["To handle non-linear separation", "To reduce dataset size to one row", "To create OTP codes", "To replace labels"],
            "answer": "To handle non-linear separation",
        },
    ],
    "supervised-learning": [
        {
            "question": "Supervised learning uses:",
            "options": ["Labeled data", "Only unlabeled data", "No training data", "Only audio signals"],
            "answer": "Labeled data",
        },
        {
            "question": "Which pair belongs to supervised learning tasks?",
            "options": ["Regression and classification", "Clustering and PCA", "Segmentation and association only", "Compression and hashing"],
            "answer": "Regression and classification",
        },
        {
            "question": "In supervised learning, the model learns a mapping between:",
            "options": ["Inputs and known outputs", "Two unrelated datasets", "Only images and videos", "Clusters and margins"],
            "answer": "Inputs and known outputs",
        },
    ],
    "unsupervised-learning": [
        {
            "question": "Unsupervised learning is mainly used when data is:",
            "options": ["Unlabeled", "Fully labeled", "Already classified", "Sorted by target value"],
            "answer": "Unlabeled",
        },
        {
            "question": "Which method is a common unsupervised learning technique?",
            "options": ["Clustering", "Linear classification only", "Binary regression", "OTP verification"],
            "answer": "Clustering",
        },
        {
            "question": "What is a common goal of unsupervised learning?",
            "options": ["Finding hidden structure in data", "Predicting exact labeled answers", "Reducing all features to zero", "Replacing training sets"],
            "answer": "Finding hidden structure in data",
        },
    ],
    "confusion-matrix": [
        {
            "question": "A confusion matrix is used to evaluate:",
            "options": ["Classification models", "Sorting algorithms", "Only regression lines", "Database storage"],
            "answer": "Classification models",
        },
        {
            "question": "Which pair is part of a confusion matrix?",
            "options": ["True Positive and False Positive", "Mean and variance", "Bias and intercept", "Node and edge"],
            "answer": "True Positive and False Positive",
        },
        {
            "question": "Precision is based on which values?",
            "options": ["True Positives and False Positives", "True Negatives and variance", "Only False Negatives", "Learning rate and epochs"],
            "answer": "True Positives and False Positives",
        },
    ],
    "overfitting-basics": [
        {
            "question": "A model that performs very well on training data but poorly on test data is likely:",
            "options": ["Overfitted", "Underfitted", "Perfectly generalized", "Untrained"],
            "answer": "Overfitted",
        },
        {
            "question": "Which method can help reduce overfitting?",
            "options": ["Cross-validation", "Memorizing training data more deeply", "Removing all testing data", "Using only one example"],
            "answer": "Cross-validation",
        },
        {
            "question": "Underfitting usually means the model is:",
            "options": ["Too simple to capture the pattern", "Too accurate on test data", "Always non-linear", "Using too many labels"],
            "answer": "Too simple to capture the pattern",
        },
    ],
}


def fallback_objective_questions(topic: str, level: str, count: int) -> list[dict]:
    slug = slugify_topic(topic)
    bank = FALLBACK_OBJECTIVE_BANK.get(slug)
    if not bank:
        details = structured_topic_details(slug, topic)
        exam_questions = details.get("examQuestions", [])
        definition = details.get("definition", f"{topic} is an ML concept.")
        formula = details.get("formula", "It is studied through concept, process, and application.")
        advantages = details.get("advantages", [])
        limitations = details.get("limitations", [])
        flow = details.get("flow", [])
        advantage = advantages[0] if advantages else f"It helps in understanding {topic}."
        limitation = limitations[0] if limitations else f"It needs careful comparison with related topics."
        flow_point = flow[0] if flow else f"Begin by learning the definition of {topic}."
        bank = [
            {
                "question": exam_questions[0] if exam_questions else f"What best defines {topic}?",
                "options": [
                    definition,
                    formula,
                    limitation,
                    advantage,
                ],
                "answer": definition,
            },
            {
                "question": exam_questions[1] if len(exam_questions) > 1 else f"Which statement is most appropriate about {topic}?",
                "options": [
                    advantage,
                    limitation,
                    formula,
                    "It should be ignored during model evaluation.",
                ],
                "answer": advantage,
            },
            {
                "question": exam_questions[2] if len(exam_questions) > 2 else f"What is the best first step while studying {topic}?",
                "options": [
                    flow_point,
                    limitation,
                    "Avoid all examples and applications",
                    "Study only final answers without concept",
                ],
                "answer": flow_point,
            },
        ]

    questions = []
    for index in range(count):
        template = bank[index % len(bank)]
        questions.append({
            "question": template["question"],
            "options": template["options"][:],
            "answer": template["answer"],
        })
    return questions


def fallback_subjective_questions(topic: str, level: str, difficulty: str, count: int) -> list[dict]:
    slug = slugify_topic(topic)
    details = structured_topic_details(slug, topic)
    exam_questions = details.get("examQuestions", [])
    example = ", ".join(details.get("example", [])[:1]) or f"one example of {topic}"
    base_questions = [
        {
            "question": exam_questions[0] if exam_questions else f"Define {topic} and explain its core idea.",
            "answerGuide": f"Write the definition, explain the main concept clearly, and add {example}.",
        },
        {
            "question": exam_questions[1] if len(exam_questions) > 1 else f"Explain {topic} with a suitable example.",
            "answerGuide": f"Start with the meaning of {topic}, explain how it works, and include {example}.",
        },
        {
            "question": exam_questions[2] if len(exam_questions) > 2 else f"Write a short note on {topic} for {level} students.",
            "answerGuide": f"Cover definition, working, one advantage, one limitation, and exam-focused revision points in a {difficulty.lower()} level answer.",
        },
    ]

    questions = []
    for index in range(count):
        template = base_questions[index % len(base_questions)]
        questions.append({
            "question": template["question"],
            "answerGuide": template["answerGuide"],
        })
    return questions


def fallback_questions(payload: dict) -> dict:
    topic = str(payload.get("topic", "Machine Learning")).strip() or "Machine Learning"
    level = str(payload.get("level", "UG")).strip() or "UG"
    difficulty = str(payload.get("difficulty", "Easy")).strip() or "Easy"
    count = max(1, min(int(payload.get("count", 5) or 5), 10))
    question_type = str(payload.get("questionType", "objective")).strip()

    if question_type == "subjective":
        questions = fallback_subjective_questions(topic, level, difficulty, count)
        return {
            "questionType": "subjective",
            "questions": questions,
            "generator": "fallback",
        }

    questions = fallback_objective_questions(topic, level, count)
    return {
        "questionType": "objective",
        "questions": questions,
        "generator": "fallback",
    }


def generate_questions(payload: dict) -> dict:
    api_key = get_secret("OPENAI_API_KEY")
    if not api_key:
        return fallback_questions(payload)

    topic = str(payload.get("topic", "Machine Learning")).strip() or "Machine Learning"
    level = str(payload.get("level", "UG")).strip() or "UG"
    difficulty = str(payload.get("difficulty", "Easy")).strip() or "Easy"
    count = max(1, min(int(payload.get("count", 5) or 5), 10))
    question_type = str(payload.get("questionType", "objective")).strip()
    focus = str(payload.get("focus", "")).strip()
    goal = str(payload.get("goal", "")).strip()
    subject = str(payload.get("subject", "Machine Learning")).strip() or "Machine Learning"

    if question_type == "subjective":
        schema_hint = (
            '{"questionType":"subjective","questions":[{"question":"...","answerGuide":"..."}]}'
        )
        prompt = (
            f"Generate {count} subjective {subject} questions for topic {topic}. "
            f"Level: {level}. Difficulty: {difficulty}. Focus: {focus}. "
            "Return strict JSON only in this shape: "
            + schema_hint
        )
    else:
        schema_hint = (
            '{"questionType":"objective","questions":[{"question":"...","options":["...","...","...","..."],"answer":"..."}]}'
        )
        prompt = (
            f"Generate {count} objective {subject} questions for topic {topic}. "
            f"Level: {level}. Difficulty: {difficulty}. Goal: {goal}. "
            "Each question must have exactly 4 options and one correct answer. "
            "Return strict JSON only in this shape: "
            + schema_hint
        )

    try:
        response_payload = make_openai_request({
            "model": get_secret("EDU_AI_CHAT_MODEL", "gpt-4.1-mini"),
            "messages": [
                {"role": "system", "content": "You generate clean educational question sets and return valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        })
    except Exception as exc:
        if is_quota_error(exc):
            fallback = fallback_questions(payload)
            fallback["notice"] = "OpenAI quota reached. Showing built-in questions."
            return fallback
        raise

    answer = extract_chat_completions_text(response_payload)
    if not answer:
        raise RuntimeError("Question generator returned empty output.")

    try:
        parsed = json.loads(answer)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Question generator returned invalid JSON.") from exc

    if not isinstance(parsed, dict) or "questions" not in parsed:
        raise RuntimeError("Question generator returned unexpected data.")

    parsed["generator"] = "openai"
    return parsed


class EduAIHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            json_response(self, HTTPStatus.OK, {"ok": True, "status": "running"})
            return

        if parsed.path == "/api/config-status":
            self.handle_config_status()
            return

        if parsed.path == "/api/syllabus":
            self.handle_syllabus(parsed.query)
            return

        if parsed.path == "/api/topic":
            self.handle_topic(parsed.query)
            return

        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/api/send-otp":
            self.handle_send_otp()
            return

        if parsed.path == "/api/verify-otp":
            self.handle_verify_otp()
            return

        if parsed.path == "/api/chat":
            self.handle_chat()
            return

        if parsed.path == "/api/generate-questions":
            self.handle_generate_questions()
            return

        if parsed.path == "/api/save-config":
            self.handle_save_config()
            return

        if parsed.path == "/api/save-syllabus":
            self.handle_save_syllabus()
            return

        if parsed.path == "/api/reset-syllabus":
            self.handle_reset_syllabus()
            return

        json_response(self, HTTPStatus.NOT_FOUND, {"ok": False, "message": "Route not found."})

    def serve_static(self, request_path: str) -> None:
        target_path = "index.html" if request_path in ("", "/") else request_path.lstrip("/")
        file_path = (PROJECT_ROOT / target_path).resolve()

        if PROJECT_ROOT not in file_path.parents and file_path != PROJECT_ROOT:
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return

        if file_path.is_dir():
            file_path = file_path / "index.html"

        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        content_type, _ = mimetypes.guess_type(str(file_path))
        content = file_path.read_bytes()

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def handle_send_otp(self) -> None:
        cleanup_expired_otps()

        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter a valid email address."})
            return

        otp = f"{random.randint(0, 999999):06d}"
        OTP_STORE[email] = {
            "otp": otp,
            "expires_at": time.time() + OTP_TTL_SECONDS,
        }

        if can_send_email():
            try:
                send_otp_email(email, otp)
            except Exception as exc:
                json_response(
                    self,
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "ok": False,
                        "message": "Failed to send OTP email. Check SMTP settings.",
                        "details": str(exc),
                    },
                )
                return

            json_response(
                self,
                HTTPStatus.OK,
                {
                    "ok": True,
                    "message": "OTP sent to your email.",
                    "delivery": "email",
                },
            )
            return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "SMTP is not configured yet. OTP generated in development mode.",
                "delivery": "development",
                "devOtp": otp,
            },
        )

    def handle_verify_otp(self) -> None:
        cleanup_expired_otps()

        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        name = str(payload.get("name", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        level = str(payload.get("level", "")).strip()
        otp = str(payload.get("otp", "")).strip()

        if not name:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter your full name."})
            return

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter a valid email address."})
            return

        if level not in {"UG", "PG", "BTech", "MTech"}:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Select a valid academic level."})
            return

        otp_entry = OTP_STORE.get(email)
        if not otp_entry:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Send OTP first or request a new OTP."})
            return

        if otp_entry["otp"] != otp:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Incorrect OTP."})
            return

        OTP_STORE.pop(email, None)
        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Login verified successfully.",
                "student": {
                    "name": name,
                    "email": email,
                    "level": level,
                },
            },
        )

    def handle_chat(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        messages = payload.get("messages", [])
        student_level = str(payload.get("level", "")).strip()

        if not isinstance(messages, list):
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Messages must be a list."})
            return

        try:
            answer = generate_chat_response(messages, student_level)
        except Exception as exc:
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {
                    "ok": False,
                    "message": "Real AI chat is not available right now.",
                    "details": str(exc),
                },
            )
            return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "answer": answer,
            },
        )

    def handle_generate_questions(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        try:
            generated = generate_questions(payload)
        except Exception as exc:
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {
                    "ok": False,
                    "message": "Could not generate questions right now.",
                    "details": str(exc),
                },
            )
            return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "result": generated,
            },
        )

    def handle_config_status(self) -> None:
        config = load_local_config()
        api_key = get_secret("OPENAI_API_KEY")
        chat_model = get_secret("EDU_AI_CHAT_MODEL", "gpt-4.1-mini")
        smtp_ready = can_send_email()

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "openaiConfigured": bool(api_key),
                "chatModel": chat_model,
                "smtpConfigured": smtp_ready,
                "smtpHost": smtp_settings()["host"],
                "usingLocalConfig": bool(config),
            },
        )

    def handle_syllabus(self, query: str) -> None:
        params = parse_qs(query)
        level = str(params.get("level", ["UG"])[0]).strip()
        email = str(params.get("email", [""])[0]).strip().lower()

        if level not in VALID_LEVELS:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid level."})
            return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "syllabus": syllabus_payload(level, email),
            },
        )

    def handle_topic(self, query: str) -> None:
        params = parse_qs(query)
        slug = str(params.get("slug", [""])[0]).strip()

        topic = topic_payload(slug)
        if not topic:
            json_response(self, HTTPStatus.NOT_FOUND, {"ok": False, "message": "Topic note not found."})
            return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "topic": topic,
            },
        )

    def handle_save_config(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        api_key = str(payload.get("OPENAI_API_KEY", "")).strip()
        chat_model = str(payload.get("EDU_AI_CHAT_MODEL", "gpt-4.1-mini")).strip() or "gpt-4.1-mini"
        smtp_host = str(payload.get("EDU_AI_SMTP_HOST", "")).strip()
        smtp_port = str(payload.get("EDU_AI_SMTP_PORT", "")).strip()
        smtp_username = str(payload.get("EDU_AI_SMTP_USERNAME", "")).strip()
        smtp_password = str(payload.get("EDU_AI_SMTP_PASSWORD", "")).strip()
        from_email = str(payload.get("EDU_AI_FROM_EMAIL", "")).strip()

        if not api_key:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "OpenAI API key is required."})
            return

        config = load_local_config()
        config["OPENAI_API_KEY"] = api_key
        config["EDU_AI_CHAT_MODEL"] = chat_model

        if smtp_host:
            config["EDU_AI_SMTP_HOST"] = smtp_host
        if smtp_port:
            config["EDU_AI_SMTP_PORT"] = smtp_port
        if smtp_username:
            config["EDU_AI_SMTP_USERNAME"] = smtp_username
            if smtp_username.endswith("@gmail.com"):
                config["EDU_AI_SMTP_HOST"] = config.get("EDU_AI_SMTP_HOST") or "smtp.gmail.com"
                config["EDU_AI_SMTP_PORT"] = config.get("EDU_AI_SMTP_PORT") or "587"
                config["EDU_AI_FROM_EMAIL"] = from_email or smtp_username
        if smtp_password:
            config["EDU_AI_SMTP_PASSWORD"] = smtp_password
        if from_email:
            config["EDU_AI_FROM_EMAIL"] = from_email

        save_local_config(config)
        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Local server configuration saved.",
            },
        )

    def handle_save_syllabus(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        level = str(payload.get("level", "")).strip()
        custom_title = str(payload.get("customTitle", "")).strip()
        custom_text = str(payload.get("customText", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Valid email is required."})
            return

        if level not in VALID_LEVELS:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Valid level is required."})
            return

        if not custom_text:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter your custom syllabus."})
            return

        store = load_syllabus_store()
        store[syllabus_key(email, level)] = {
            "customTitle": custom_title or f"{level} Custom ML Syllabus",
            "customText": custom_text,
            "updatedAt": int(time.time()),
        }
        save_syllabus_store(store)

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Custom syllabus saved.",
                "syllabus": syllabus_payload(level, email),
            },
        )

    def handle_reset_syllabus(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        level = str(payload.get("level", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Valid email is required."})
            return

        if level not in VALID_LEVELS:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Valid level is required."})
            return

        store = load_syllabus_store()
        store.pop(syllabus_key(email, level), None)
        save_syllabus_store(store)

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Custom syllabus removed.",
                "syllabus": syllabus_payload(level, email),
            },
        )


def run() -> None:
    os.chdir(PROJECT_ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", 8000), EduAIHandler)
    print("Edu AI ML is running at http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    run()
