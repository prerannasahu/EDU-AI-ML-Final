import base64
import json
import mimetypes
import os
import random
import re
import smtplib
import ssl
import subprocess
import time
from email.message import EmailMessage
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.error import HTTPError
from urllib.request import Request, urlopen

try:
    from PIL import Image, ImageFilter, ImageOps
except Exception:
    Image = None
    ImageFilter = None
    ImageOps = None

try:
    import fitz
except Exception:
    fitz = None


PROJECT_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = PROJECT_ROOT / "server_secrets.json"
SYLLABUS_STORE_PATH = PROJECT_ROOT / "syllabus_store.json"
PRACTICE_STORE_PATH = PROJECT_ROOT / "practice_store.json"
EXAM_STORE_PATH = PROJECT_ROOT / "exam_store.json"
FEEDBACK_STORE_PATH = PROJECT_ROOT / "feedback_store.json"
RUBRIC_STORE_PATH = PROJECT_ROOT / "rubric_store.json"
UPLOADS_DIR = PROJECT_ROOT / "uploads"
OTP_STORE = {}
OTP_TTL_SECONDS = 300
OPENAI_API_URL = "https://api.openai.com/v1/responses"
OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"
HUGGINGFACE_CHAT_COMPLETIONS_URL = "https://router.huggingface.co/v1/chat/completions"
DEEPSEEK_CHAT_COMPLETIONS_URL = "https://api.deepseek.com/chat/completions"
GEMINI_GENERATE_CONTENT_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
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

SYLLABUS_MODULE_META = {
    "ML Basics": {
        "goal": "Build a simple foundation before starting algorithms.",
        "outcomes": [
            "Understand what AI, ML, and deep learning mean.",
            "Recognize basic ML workflow and data terms.",
            "Relate ML to real-world student-friendly examples.",
        ],
        "weeks": "Weeks 1-2",
    },
    "Math Basics": {
        "goal": "Learn only the math needed to understand beginner ML.",
        "outcomes": [
            "Read vectors, matrices, and basic probability ideas.",
            "Interpret mean, variance, and simple trends.",
            "Use formulas as support, not memorization only.",
        ],
        "weeks": "Weeks 3-4",
    },
    "Core Models": {
        "goal": "Study the first machine learning algorithms in a clear order.",
        "outcomes": [
            "Differentiate regression and classification.",
            "Identify when to use linear models, KNN, and trees.",
            "Explain each model with one simple example.",
        ],
        "weeks": "Weeks 5-7",
    },
    "Practice and Mini Projects": {
        "goal": "Move from concept learning to revision and practice.",
        "outcomes": [
            "Read simple model results and accuracy values.",
            "Recognize overfitting in a basic way.",
            "Complete a small ML practice project.",
        ],
        "weeks": "Weeks 8-10",
    },
    "ML Foundations": {
        "goal": "Strengthen theoretical understanding of machine learning systems.",
        "outcomes": [
            "Explain learning paradigms and bias-variance tradeoff.",
            "Understand why preprocessing and feature engineering matter.",
            "Prepare for deeper ML algorithm study.",
        ],
        "weeks": "Weeks 1-3",
    },
    "Mathematics for ML": {
        "goal": "Connect mathematical ideas to model behavior and optimization.",
        "outcomes": [
            "Interpret matrices and distributions in ML context.",
            "Understand why optimization reduces error.",
            "Build confidence for advanced derivations and formulas.",
        ],
        "weeks": "Weeks 4-6",
    },
    "Algorithms": {
        "goal": "Develop stronger understanding of classical ML algorithms.",
        "outcomes": [
            "Compare regression, SVM, Naive Bayes, and clustering methods.",
            "Choose a suitable algorithm for a problem type.",
            "Revise algorithm assumptions for exam answers.",
        ],
        "weeks": "Weeks 7-10",
    },
    "Evaluation and Applications": {
        "goal": "Learn how to judge model quality and connect theory to practice.",
        "outcomes": [
            "Use confusion matrix and derived metrics correctly.",
            "Understand cross-validation and its importance.",
            "Apply metrics in simple case-study thinking.",
        ],
        "weeks": "Weeks 11-12",
    },
    "Programming and Data": {
        "goal": "Prepare students for coding-based ML work.",
        "outcomes": [
            "Use Python libraries for data work.",
            "Clean and explore datasets before modeling.",
            "Read graphs and patterns clearly.",
        ],
        "weeks": "Weeks 1-3",
    },
    "Math and Modeling": {
        "goal": "Connect coding practice with mathematical model understanding.",
        "outcomes": [
            "Understand linear algebra and probability in applied ML.",
            "Explain loss functions and gradient descent.",
            "Connect formulas to training output.",
        ],
        "weeks": "Weeks 4-6",
    },
    "ML Algorithms": {
        "goal": "Study major ML algorithms from both theory and implementation views.",
        "outcomes": [
            "Implement core algorithms on small datasets.",
            "Compare models by behavior and output.",
            "Describe strengths and limitations clearly.",
        ],
        "weeks": "Weeks 7-10",
    },
    "Deployment and Projects": {
        "goal": "Shift from learner mindset to builder mindset.",
        "outcomes": [
            "Think in terms of pipeline and integration.",
            "Evaluate models inside a project workflow.",
            "Present ML projects clearly and confidently.",
        ],
        "weeks": "Weeks 11-12",
    },
    "Advanced Foundations": {
        "goal": "Prepare for research-level understanding of ML foundations.",
        "outcomes": [
            "Explain statistical learning and optimization choices.",
            "Understand generalization and feature selection deeply.",
            "Build a base for advanced modeling.",
        ],
        "weeks": "Weeks 1-3",
    },
    "Advanced Algorithms": {
        "goal": "Study algorithms beyond the beginner level.",
        "outcomes": [
            "Understand ensembles, kernels, and probabilistic methods.",
            "Compare advanced techniques for suitable problems.",
            "Use dimensionality reduction with proper intuition.",
        ],
        "weeks": "Weeks 4-7",
    },
    "Model Analysis": {
        "goal": "Improve model quality through disciplined analysis.",
        "outcomes": [
            "Perform error analysis and tuning logic.",
            "Choose models using structured experiment design.",
            "Track changes systematically for research and practice.",
        ],
        "weeks": "Weeks 8-10",
    },
    "Research and Application": {
        "goal": "Prepare for dissertation, capstone, or advanced application work.",
        "outcomes": [
            "Read ML papers in a structured manner.",
            "Formulate research problems clearly.",
            "Connect experiments to final academic work.",
        ],
        "weeks": "Weeks 11-12",
    },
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

FULL_TOPIC_NOTES = {
    "training-data-and-features": {
        "title": "Training Data and Features",
        "category": "Foundation",
        "intro": "Training data is the set of examples used to teach a machine learning model. Features are the input values from that data that help the model learn patterns and make predictions.",
        "definition": "Training data is the dataset used for learning, and features are the measurable input variables used by the model.",
        "formula": "Features (X) -> model learns pattern -> target/output (y)",
        "flow": ["Collect training examples", "Identify useful features", "Separate the target output", "Train the model on the dataset"],
        "algorithm": ["Gather past examples related to the problem", "Clean missing or noisy values", "Choose meaningful input columns as features", "Train the model using features and target values"],
        "example": ["For house price prediction, area and number of rooms are features while price is the target.", "For student result prediction, study hours and attendance can be features while marks are the target."],
        "codeExample": "import pandas as pd\n\nframe = pd.DataFrame({\n    'study_hours': [2, 4, 6, 8],\n    'attendance': [60, 70, 80, 90],\n    'marks': [45, 55, 68, 80]\n})\n\nX = frame[['study_hours', 'attendance']]\ny = frame['marks']\nprint(X)\nprint(y)",
        "advantages": ["Gives the model real examples to learn from.", "Good features improve prediction quality."],
        "limitations": ["Poor features reduce model performance.", "Noisy or small data can mislead the model."],
        "revision": ["Training data teaches the model.", "Features are input variables.", "Target is the output to be predicted."],
        "examQuestions": ["What is training data in machine learning?", "What are features?", "Differentiate features and target with one example."],
        "sections": [
            {
                "heading": "Why this topic matters",
                "points": [
                    "Every machine learning algorithm depends on data first.",
                    "Even a strong model performs badly if the features are weak.",
                    "Students should understand data, features, and target before studying algorithms."
                ]
            },
            {
                "heading": "How to identify features",
                "points": [
                    "Look at the problem and ask which values influence the output.",
                    "Keep useful columns and remove unrelated ones.",
                    "Convert text, categories, or dates into a form the model can understand."
                ]
            }
        ]
    },
    "data-preprocessing": {
        "title": "Data Preprocessing",
        "category": "ML Foundations",
        "intro": "Data preprocessing is the step where raw data is cleaned and prepared before training a machine learning model. It improves the quality and usefulness of the dataset.",
        "definition": "Data preprocessing is the process of cleaning, transforming, and organizing raw data into a suitable form for machine learning.",
        "formula": "Raw data -> cleaning -> transformation -> ready dataset",
        "flow": ["Collect raw data", "Handle missing and duplicate values", "Encode or scale data if needed", "Prepare final dataset for training"],
        "algorithm": ["Remove duplicate or irrelevant rows", "Handle missing values using deletion or filling", "Convert categorical data to numeric form", "Scale values when the model depends on feature magnitude"],
        "example": ["Replacing missing marks with average marks.", "Converting city names into encoded numeric values."],
        "codeExample": "import pandas as pd\nfrom sklearn.preprocessing import LabelEncoder\n\nframe = pd.DataFrame({'city': ['A', 'B', 'A'], 'marks': [80, None, 75]})\nframe['marks'] = frame['marks'].fillna(frame['marks'].mean())\nframe['city'] = LabelEncoder().fit_transform(frame['city'])\nprint(frame)",
        "advantages": ["Improves data quality before training.", "Reduces errors caused by messy raw data."],
        "limitations": ["Wrong preprocessing can remove useful information.", "Different models may need different preprocessing steps."],
        "revision": ["Preprocessing happens before model training.", "It includes cleaning, encoding, and scaling.", "Better data usually leads to better results."],
        "examQuestions": ["What is data preprocessing?", "Why is preprocessing necessary in ML?", "List common preprocessing steps."],
        "sections": [
            {
                "heading": "Main preprocessing tasks",
                "points": [
                    "Handling missing values.",
                    "Removing duplicates.",
                    "Encoding categorical values.",
                    "Feature scaling and normalization."
                ]
            },
            {
                "heading": "Why students should care",
                "points": [
                    "A strong algorithm cannot fix very poor data automatically.",
                    "Preprocessing is one of the most practical parts of every ML project.",
                    "This topic appears in projects, interviews, and exams."
                ]
            }
        ]
    },
    "gradient-descent": {
        "title": "Gradient Descent",
        "category": "Optimization",
        "intro": "Gradient descent is an optimization technique used to reduce model error by updating parameters step by step in the direction that lowers the loss function.",
        "definition": "Gradient descent is an iterative method for minimizing error by adjusting model parameters repeatedly.",
        "formula": "new parameter = old parameter - learning_rate * gradient",
        "flow": ["Start with initial parameters", "Compute model error", "Find gradient of error", "Update parameters repeatedly"],
        "algorithm": ["Initialize the model weights", "Calculate predictions and loss", "Find the gradient of the loss", "Update the weights until the error becomes smaller"],
        "example": ["In linear regression, gradient descent adjusts slope and intercept to reduce prediction error.", "It is also used in neural network training."],
        "codeExample": "weight = 0.5\nlearning_rate = 0.1\ngradient = 2.0\nnew_weight = weight - learning_rate * gradient\nprint(new_weight)",
        "advantages": ["Simple and widely used optimization method.", "Works for many ML models."],
        "limitations": ["Sensitive to learning rate.", "Can be slow or unstable with poor settings."],
        "revision": ["Gradient descent reduces loss.", "Learning rate controls update size.", "Used in many training algorithms."],
        "examQuestions": ["What is gradient descent?", "Write the update rule of gradient descent.", "Why is learning rate important?"],
        "sections": [
            {
                "heading": "How to imagine it",
                "points": [
                    "Think of standing on a hill and walking toward the lowest point.",
                    "The gradient shows the direction of steepest increase, so we move in the opposite direction.",
                    "Each update step should reduce the error if the learning rate is chosen well."
                ]
            }
        ]
    },
    "naive-bayes": {
        "title": "Naive Bayes",
        "category": "Algorithm",
        "intro": "Naive Bayes is a probability-based classification algorithm that applies Bayes' theorem with the assumption that features are independent of each other given the class.",
        "definition": "Naive Bayes is a supervised learning algorithm that classifies data using conditional probability.",
        "formula": "P(Class | Features) proportional to P(Features | Class) * P(Class)",
        "flow": ["Read training data by class", "Estimate probabilities", "Apply Bayes rule", "Choose the class with highest probability"],
        "algorithm": ["Compute prior probability for each class", "Compute likelihood of each feature given the class", "Combine probabilities using Bayes theorem", "Assign the class with the highest posterior probability"],
        "example": ["Email spam filtering is a common use of Naive Bayes.", "It is also used in document and sentiment classification."],
        "codeExample": "from sklearn.naive_bayes import GaussianNB\n\nmodel = GaussianNB()\nmodel.fit(X_train, y_train)\nprediction = model.predict(X_test)\nprint(prediction)",
        "advantages": ["Fast and simple to train.", "Works well for text classification tasks."],
        "limitations": ["Assumes feature independence, which is often not fully true.", "May be less accurate when the assumption fails strongly."],
        "revision": ["Naive Bayes is probability-based.", "It is used for classification.", "It assumes independent features."],
        "examQuestions": ["What is Naive Bayes?", "Why is it called naive?", "State one application of Naive Bayes."],
        "sections": [
            {
                "heading": "Why it is useful for beginners",
                "points": [
                    "It connects probability with machine learning classification.",
                    "The method is simple enough to write clearly in exams.",
                    "It shows how mathematical reasoning is used in ML."
                ]
            }
        ]
    },
    "precision-and-recall": {
        "title": "Precision and Recall",
        "category": "Evaluation",
        "intro": "Precision and recall are evaluation metrics for classification models. They are especially important when different types of mistakes have different importance.",
        "definition": "Precision shows how many predicted positive cases were actually correct, while recall shows how many real positive cases were successfully found by the model.",
        "formula": "Precision = TP / (TP + FP) | Recall = TP / (TP + FN)",
        "flow": ["Build confusion matrix values", "Use TP, FP, and FN", "Calculate precision", "Calculate recall"],
        "algorithm": ["Find true positives, false positives, and false negatives", "Apply the precision formula", "Apply the recall formula", "Interpret both values together"],
        "example": ["In disease detection, high recall helps catch more real patients.", "In spam detection, high precision reduces wrongly blocked normal emails."],
        "codeExample": "from sklearn.metrics import precision_score, recall_score\n\nprint(precision_score(y_true, y_pred))\nprint(recall_score(y_true, y_pred))",
        "advantages": ["Gives better understanding than accuracy alone.", "Helps judge models where positive cases matter."],
        "limitations": ["One metric alone is not enough.", "Needs confusion matrix understanding first."],
        "revision": ["Precision focuses on predicted positives.", "Recall focuses on actual positives.", "Both are derived from TP, FP, and FN."],
        "examQuestions": ["Define precision and recall.", "Write the formulas for precision and recall.", "Why are they important in classification?"],
        "sections": [
            {
                "heading": "How to remember the difference",
                "points": [
                    "Precision asks: of what the model predicted positive, how much was correct?",
                    "Recall asks: of what was actually positive, how much did the model find?",
                    "Use examples like spam or disease prediction to remember them clearly."
                ]
            }
        ]
    },
    "cross-validation": {
        "title": "Cross-Validation",
        "category": "Evaluation",
        "intro": "Cross-validation is a model evaluation method used to estimate how well a machine learning model will perform on unseen data. It is more reliable than testing with only one train-test split.",
        "definition": "Cross-validation is the process of splitting data into multiple parts and repeatedly training and testing the model to get a more dependable performance estimate.",
        "formula": "K-fold cross-validation divides the data into K parts and uses one part for testing at a time.",
        "flow": ["Split dataset into folds", "Train on most folds", "Test on one fold", "Repeat and average the scores"],
        "algorithm": ["Choose the number of folds such as 5 or 10", "Use one fold as test data and the others as train data", "Repeat until each fold has been used for testing", "Average the performance values"],
        "example": ["In 5-fold cross-validation, the model is trained 5 times using a different test fold each time.", "This reduces dependence on one lucky or unlucky split."],
        "codeExample": "from sklearn.model_selection import cross_val_score\nfrom sklearn.tree import DecisionTreeClassifier\n\nmodel = DecisionTreeClassifier()\nscores = cross_val_score(model, X, y, cv=5)\nprint(scores)\nprint(scores.mean())",
        "advantages": ["Provides more reliable evaluation.", "Uses the dataset efficiently."],
        "limitations": ["Takes more time than one simple train-test split.", "Can be expensive for large datasets."],
        "revision": ["Cross-validation repeats training and testing.", "K-fold is the common method.", "It improves trust in model evaluation."],
        "examQuestions": ["What is cross-validation?", "Explain K-fold cross-validation.", "Why is cross-validation preferred over one train-test split?"],
        "sections": [
            {
                "heading": "Why it matters in projects",
                "points": [
                    "It reduces overconfidence in one single test score.",
                    "It helps compare models more fairly.",
                    "Students can report average performance instead of one random result."
                ]
            }
        ]
    },
    "python-for-ml": {
        "title": "Python for ML",
        "category": "Programming",
        "intro": "Python is the most widely used programming language in machine learning because it is readable, easy to learn, and supported by many strong libraries for data and models.",
        "definition": "Python for ML means using Python and its libraries to load data, preprocess it, train models, and evaluate results.",
        "formula": "Python + libraries + dataset -> ML workflow",
        "flow": ["Write Python code", "Load and inspect data", "Train a model with libraries", "Evaluate predictions"],
        "algorithm": ["Install required libraries", "Load the dataset using pandas or NumPy", "Train a model using scikit-learn", "Check the output and improve the pipeline"],
        "example": ["Using pandas to read a CSV file.", "Using scikit-learn to train a classification model."],
        "codeExample": "import pandas as pd\nfrom sklearn.linear_model import LinearRegression\n\nframe = pd.read_csv('data.csv')\nX = frame[['feature1', 'feature2']]\ny = frame['target']\nmodel = LinearRegression()\nmodel.fit(X, y)",
        "advantages": ["Easy syntax for beginners.", "Very strong ecosystem for ML and data science."],
        "limitations": ["Needs library practice for real projects.", "Can be slower than low-level languages in some tasks."],
        "revision": ["Python is beginner-friendly.", "pandas, NumPy, and scikit-learn are important ML tools.", "Python is used widely in ML projects."],
        "examQuestions": ["Why is Python popular in machine learning?", "Name important Python libraries for ML.", "Write a short note on Python for ML."],
        "sections": [
            {
                "heading": "Important libraries",
                "points": [
                    "NumPy for numerical arrays.",
                    "pandas for structured data handling.",
                    "matplotlib and seaborn for visualization.",
                    "scikit-learn for machine learning algorithms."
                ]
            }
        ]
    },
    "numpy-and-pandas-basics": {
        "title": "NumPy and pandas Basics",
        "category": "Programming",
        "intro": "NumPy and pandas are two important Python libraries used in machine learning. NumPy handles numerical arrays, while pandas helps manage datasets in table form.",
        "definition": "NumPy is used for array-based numerical computation, and pandas is used for loading, cleaning, and analyzing structured data.",
        "formula": "NumPy -> arrays | pandas -> DataFrame",
        "flow": ["Import libraries", "Create or load data", "Inspect rows and columns", "Use data for preprocessing and modeling"],
        "algorithm": ["Use NumPy for arrays and calculations", "Use pandas to load CSV or table data", "Inspect missing values and columns", "Prepare the cleaned dataset for model training"],
        "example": ["Use pandas to read a student marks dataset.", "Use NumPy to compute average values quickly."],
        "codeExample": "import numpy as np\nimport pandas as pd\n\narr = np.array([1, 2, 3])\nframe = pd.DataFrame({'marks': [70, 80, 90]})\nprint(arr.mean())\nprint(frame.head())",
        "advantages": ["Makes data work easier and faster.", "Essential for nearly every ML project."],
        "limitations": ["Needs syntax practice for beginners.", "Large datasets still need memory care."],
        "revision": ["NumPy works with arrays.", "pandas works with DataFrames.", "Both are basic tools for ML preparation."],
        "examQuestions": ["What is NumPy?", "What is pandas?", "Why are NumPy and pandas important for ML?"],
        "sections": [
            {
                "heading": "How students should learn them",
                "points": [
                    "Start with small arrays and small DataFrames.",
                    "Practice selecting rows, columns, and summary values.",
                    "Then connect the data to preprocessing and ML workflows."
                ]
            }
        ]
    },
    "decision-tree-and-random-forest": {
        "title": "Decision Tree and Random Forest",
        "category": "Algorithm",
        "intro": "Decision Tree is a tree-based supervised learning model that makes predictions through a sequence of splits. Random Forest combines many decision trees to improve accuracy and stability.",
        "definition": "A decision tree uses feature-based branches to make predictions, while a random forest is an ensemble of many decision trees whose outputs are combined.",
        "formula": "Decision Tree -> one tree of splits | Random Forest -> many trees + combined result",
        "flow": ["Choose the best feature split", "Create branches", "Repeat until stopping condition", "Combine many trees in random forest"],
        "algorithm": ["Start with the full training dataset", "Split the data using a useful feature", "Repeat the split process on child nodes", "For random forest, build many trees on random samples and combine their outputs"],
        "example": ["A decision tree can classify whether a student passes based on attendance and marks.", "A random forest can improve that prediction by combining many trees."],
        "codeExample": "from sklearn.tree import DecisionTreeClassifier\nfrom sklearn.ensemble import RandomForestClassifier\n\ntree = DecisionTreeClassifier()\nforest = RandomForestClassifier(n_estimators=100, random_state=42)\n\ntree.fit(X_train, y_train)\nforest.fit(X_train, y_train)",
        "advantages": ["Decision trees are easy to visualize.", "Random forest usually improves accuracy and reduces overfitting."],
        "limitations": ["Decision trees can overfit easily.", "Random forest is harder to interpret than a single tree."],
        "revision": ["Decision tree uses splits and branches.", "Random forest is a collection of trees.", "Random forest often gives better generalization."],
        "examQuestions": ["What is a decision tree?", "What is random forest?", "Why is random forest often better than a single decision tree?"],
        "sections": [
            {
                "heading": "Difference between the two",
                "points": [
                    "Decision tree is one single model.",
                    "Random forest is an ensemble of many trees.",
                    "Random forest usually performs better but is less interpretable."
                ]
            }
        ]
    },
    "clustering-and-pca": {
        "title": "Clustering and PCA",
        "category": "Algorithm",
        "intro": "Clustering and PCA are important unsupervised learning techniques. Clustering groups similar data points, while PCA reduces the number of features while preserving important information.",
        "definition": "Clustering is used to group similar unlabeled data, and PCA is used to reduce feature dimensions while keeping the main variance.",
        "formula": "Clustering -> group similar points | PCA -> reduce dimensions while keeping major information",
        "flow": ["Take unlabeled data", "Measure similarity or variance", "Group data or reduce dimensions", "Interpret the results"],
        "algorithm": ["For clustering, choose a method such as K-means and group similar points", "For PCA, standardize data and compute principal components", "Keep the components that preserve most variance", "Use the result for analysis, visualization, or later modeling"],
        "example": ["Customer segmentation is a clustering use case.", "Reducing many student performance features into fewer dimensions is a PCA use case."],
        "codeExample": "from sklearn.cluster import KMeans\nfrom sklearn.decomposition import PCA\n\nlabels = KMeans(n_clusters=3, random_state=42).fit_predict(X)\nreduced = PCA(n_components=2).fit_transform(X)\nprint(labels)\nprint(reduced.shape)",
        "advantages": ["Helps explore unlabeled data.", "PCA reduces complexity and supports visualization."],
        "limitations": ["Clusters may not always have clear meaning.", "PCA components can be harder to interpret than original features."],
        "revision": ["Clustering groups similar points.", "PCA reduces dimensions.", "Both are unsupervised learning methods."],
        "examQuestions": ["What is clustering?", "What is PCA?", "Differentiate clustering and PCA."],
        "sections": [
            {
                "heading": "How to study this topic",
                "points": [
                    "First understand that both methods work without target labels.",
                    "Then separate their purposes: clustering for grouping, PCA for reduction.",
                    "Use one simple dataset example for each method."
                ]
            }
        ]
    }
}

FULL_TOPIC_NOTES.update({
    "real-world-ml-examples": {
        "title": "Real-world ML Examples",
        "category": "Foundation",
        "intro": "Machine learning becomes easier to understand when students see where it is used in real life. This topic connects theory with applications that people already use every day.",
        "definition": "Real-world ML examples are practical uses of machine learning in apps, websites, systems, and industries.",
        "formula": "Data + algorithm + learned pattern -> useful prediction or decision",
        "flow": ["Choose a practical problem", "Collect related data", "Train a model", "Use predictions in the real system"],
        "algorithm": ["Identify a real-life problem such as recommendation or prediction", "Collect past data for that problem", "Train a suitable model", "Use the model output to support decisions or automation"],
        "example": ["YouTube and Netflix recommend content using learning from user behavior.", "Spam detection classifies emails automatically.", "Maps apps estimate travel time using traffic patterns."],
        "codeExample": "# Real-world ML examples are usually explained through case studies\nexamples = ['spam detection', 'recommendation system', 'house price prediction']\nprint(examples)",
        "advantages": ["Makes ML easier to understand.", "Helps students connect theory with real systems."],
        "limitations": ["Applications depend on data quality and ethics.", "Not every real-world problem is easy to model."],
        "revision": ["ML is used in recommendation, detection, prediction, and automation.", "Real examples help build intuition.", "Applications differ by data and problem type."],
        "examQuestions": ["Give real-world examples of machine learning.", "How is ML used in recommendation systems?", "Why are real-world examples useful in ML learning?"],
        "sections": [{"heading": "Why this topic matters", "points": ["Students understand algorithms better when they see their use in apps and industries.", "Real examples improve memory and concept clarity.", "This topic is useful for introductions, viva, and project explanation."]}]
    },
    "vectors-and-matrices": {
        "title": "Vectors and Matrices",
        "category": "Math Basics",
        "intro": "Vectors and matrices are the mathematical structures used to represent machine learning data. They help store features and perform calculations in an organized way.",
        "definition": "A vector is an ordered list of values, while a matrix is a row-column arrangement of many values.",
        "formula": "Vector: [x1, x2, x3] | Matrix: m x n",
        "flow": ["Represent one example as a vector", "Represent many examples as a matrix", "Apply operations such as addition or multiplication", "Use the result in model training"],
        "algorithm": ["Write feature values of one record as a vector", "Combine many records into matrix form", "Use the matrix in model calculations", "Interpret rows as examples and columns as features"],
        "example": ["One student's marks in three subjects can be a vector.", "A full class mark sheet can be a matrix."],
        "codeExample": "import numpy as np\nvector = np.array([70, 80, 90])\nmatrix = np.array([[70, 80, 90], [65, 75, 85]])\nprint(vector)\nprint(matrix)",
        "advantages": ["Makes data representation clear.", "Supports fast mathematical computation."],
        "limitations": ["Beginners can confuse shapes and dimensions.", "Wrong matrix size leads to calculation errors."],
        "revision": ["Vector means one list of values.", "Matrix means rows and columns.", "ML datasets are often stored in matrix form."],
        "examQuestions": ["What is a vector?", "What is a matrix?", "Why are matrices important in ML?"],
        "sections": [{"heading": "Use in ML", "points": ["Each row in a matrix is usually one training example.", "Each column is usually one feature.", "Many ML formulas become easier when written in matrix form."]}]
    },
    "basic-probability": {
        "title": "Basic Probability",
        "category": "Math Basics",
        "intro": "Probability is used in machine learning whenever there is uncertainty. It helps models estimate how likely an event or class is.",
        "definition": "Probability is the numerical measure of how likely an event is to happen, usually between 0 and 1.",
        "formula": "P(A) = favorable outcomes / total outcomes",
        "flow": ["Define the event", "Count possible outcomes", "Count favorable outcomes", "Calculate the probability"],
        "algorithm": ["Choose the event to study", "Find the total possible cases", "Find the cases where the event occurs", "Divide favorable cases by total cases"],
        "example": ["If 2 out of 10 emails are spam, the sample probability of spam is 0.2.", "Probability is used in Naive Bayes to classify data."],
        "codeExample": "spam = 2\ntotal = 10\nprint(spam / total)",
        "advantages": ["Helps reason about uncertain outcomes.", "Supports probabilistic ML algorithms."],
        "limitations": ["Depends on correct data interpretation.", "Small samples can give misleading probability estimates."],
        "revision": ["Probability lies between 0 and 1.", "0 means impossible and 1 means certain.", "ML uses probability in classification and uncertainty handling."],
        "examQuestions": ["Define probability.", "How is probability used in ML?", "Write the formula of basic probability."],
        "sections": [{"heading": "Why students need this", "points": ["Probability helps in understanding classification confidence.", "It supports later topics like Naive Bayes and probabilistic models.", "Simple probability examples build strong foundations."]}]
    },
    "mean-and-variance": {
        "title": "Mean and Variance",
        "category": "Math Basics",
        "intro": "Mean and variance are basic statistical measures used to understand data before modeling. Mean gives the average, and variance shows spread.",
        "definition": "Mean is the average value of data, and variance measures how far the data values spread around that average.",
        "formula": "Mean = sum of values / number of values",
        "flow": ["Calculate the average", "Compare each value with the average", "Measure spread around the average", "Use the result to understand data behavior"],
        "algorithm": ["Add all values and divide by count to get mean", "Find the difference of each value from the mean", "Square those differences", "Average the squared differences to get variance"],
        "example": ["If marks are 50, 60, and 70, the mean is 60.", "If values are widely spread, the variance becomes larger."],
        "codeExample": "import numpy as np\nvalues = np.array([50, 60, 70])\nprint(values.mean())\nprint(values.var())",
        "advantages": ["Summarizes data quickly.", "Helps in preprocessing and understanding distributions."],
        "limitations": ["Mean can be affected by outliers.", "Variance alone does not describe everything about the data."],
        "revision": ["Mean gives center.", "Variance gives spread.", "Both are basic tools in data analysis."],
        "examQuestions": ["Define mean and variance.", "Why are mean and variance useful in ML?", "What does high variance indicate?"],
        "sections": [{"heading": "Use in data understanding", "points": ["Students should compute mean to understand the central tendency of a feature.", "Variance shows whether values are tightly grouped or widely spread.", "These ideas support normalization and standardization later."]}]
    },
    "reading-data-trends": {
        "title": "Reading Data Trends",
        "category": "Math Basics",
        "intro": "Reading data trends means observing how values change, rise, fall, or repeat in a dataset. It is one of the first steps in understanding data before training a model.",
        "definition": "A data trend is the general pattern or direction visible in data over examples, time, or groups.",
        "formula": "Trend analysis = observe pattern in values over rows, columns, or time",
        "flow": ["Collect data", "Read value changes", "Observe rising, falling, or grouped behavior", "Use the trend to guide model choice"],
        "algorithm": ["Inspect tables or graphs", "Compare values across rows or time", "Look for increase, decrease, clusters, or irregular behavior", "Summarize the trend in simple words"],
        "example": ["If sales rise every month, the trend is increasing.", "If marks improve with study hours, the data shows a positive trend."],
        "codeExample": "values = [10, 15, 20, 25]\ntrend = 'increasing' if values[-1] > values[0] else 'not increasing'\nprint(trend)",
        "advantages": ["Improves data understanding before modeling.", "Helps choose suitable features and algorithms."],
        "limitations": ["Visual trend may not always mean strong causal relation.", "Hidden noise can confuse trend reading."],
        "revision": ["Trend means general pattern in data.", "Trends can be increasing, decreasing, stable, or seasonal.", "Trend reading supports better ML decisions."],
        "examQuestions": ["What is a data trend?", "Why is trend reading useful in ML?", "Give one example of a positive trend."],
        "sections": [{"heading": "How students should study it", "points": ["Use simple tables and line graphs.", "Write what is changing and in which direction.", "Relate observed trends to possible predictions or decisions."]}]
    }
})

FULL_TOPIC_NOTES.update({
    "case-study-learning": {
        "title": "Case-study Learning",
        "category": "Applications",
        "intro": "Case-study learning means understanding machine learning by studying complete practical examples. It helps students connect data, preprocessing, model choice, evaluation, and result interpretation in one flow.",
        "definition": "Case-study learning is the study of an end-to-end ML example to understand how different steps work together.",
        "formula": "Problem -> data -> preprocessing -> model -> evaluation -> conclusion",
        "flow": ["Choose one real problem", "Study the data", "Prepare and train the model", "Evaluate and explain the result"],
        "algorithm": ["Read the problem statement carefully", "Identify the input data and target", "Understand preprocessing and model choice", "Review evaluation and final conclusion"],
        "example": ["Student marks prediction can be used as a simple case study.", "Spam detection can be studied as a full classification case."],
        "codeExample": "# Case studies are best explained as workflow examples\nsteps = ['problem', 'data', 'model', 'evaluation']\nprint(steps)",
        "advantages": ["Improves practical understanding.", "Helps students see the complete ML pipeline."],
        "limitations": ["Needs time to study fully.", "One case study may not cover all model types."],
        "revision": ["Case study means end-to-end example.", "It connects theory with practice.", "Useful for projects and viva."],
        "examQuestions": ["What is case-study learning in ML?", "Why are case studies useful?", "List the common stages of an ML case study."],
        "sections": [{"heading": "Why students should use case studies", "points": ["They show how topics connect in real work.", "They improve project understanding.", "They help in explaining ML clearly during presentation or viva."]}]
    },
    "data-cleaning": {
        "title": "Data Cleaning",
        "category": "Programming and Data",
        "intro": "Data cleaning is the process of fixing messy, incomplete, duplicate, or inconsistent data before using it in machine learning.",
        "definition": "Data cleaning is a preprocessing step where incorrect or incomplete data is corrected, removed, or standardized.",
        "formula": "Raw data -> cleaned data -> better training quality",
        "flow": ["Inspect the dataset", "Find missing or duplicate values", "Fix or remove bad entries", "Prepare cleaner data for modeling"],
        "algorithm": ["Read the dataset carefully", "Check missing values, duplicates, and wrong formats", "Fill, remove, or correct those issues", "Verify the cleaned dataset before training"],
        "example": ["Removing duplicate student records.", "Filling missing marks with average values."],
        "codeExample": "import pandas as pd\nframe = pd.DataFrame({'marks': [80, None, 75, 75]})\nframe = frame.drop_duplicates()\nframe['marks'] = frame['marks'].fillna(frame['marks'].mean())\nprint(frame)",
        "advantages": ["Improves data quality.", "Reduces training errors caused by bad data."],
        "limitations": ["Wrong cleaning can remove useful information.", "Needs careful judgment instead of blind deletion."],
        "revision": ["Data cleaning handles missing, duplicate, and inconsistent values.", "It is done before training.", "Cleaner data improves model results."],
        "examQuestions": ["What is data cleaning?", "Why is data cleaning important in ML?", "Give two common data cleaning tasks."],
        "sections": [{"heading": "Common cleaning tasks", "points": ["Handling missing values.", "Removing duplicates.", "Correcting wrong formats and inconsistent values."]}]
    },
    "visualization-basics": {
        "title": "Visualization Basics",
        "category": "Programming and Data",
        "intro": "Data visualization helps students and analysts understand patterns, trends, outliers, and relationships before building a model.",
        "definition": "Visualization is the graphical representation of data using charts, graphs, and plots.",
        "formula": "Data -> chart -> pattern understanding",
        "flow": ["Load the data", "Choose a suitable chart", "Observe patterns", "Use insights to support modeling decisions"],
        "algorithm": ["Inspect the type of data", "Choose line, bar, histogram, or scatter plot", "Plot the values", "Read the pattern and summarize it"],
        "example": ["A scatter plot can show relation between study hours and marks.", "A histogram can show score distribution."],
        "codeExample": "import matplotlib.pyplot as plt\nx = [1, 2, 3, 4]\ny = [40, 50, 65, 80]\nplt.plot(x, y)\nplt.show()",
        "advantages": ["Improves data understanding quickly.", "Helps detect patterns and outliers."],
        "limitations": ["Wrong chart choice can mislead interpretation.", "Visual pattern alone is not full proof of relation."],
        "revision": ["Visualization means graph-based understanding.", "Use scatter, bar, line, and histogram plots wisely.", "It supports preprocessing and analysis."],
        "examQuestions": ["What is data visualization?", "Why is visualization useful in ML?", "Name common charts used in data analysis."],
        "sections": [{"heading": "How students should use it", "points": ["See patterns before training the model.", "Use plots to explain data in projects and presentations.", "Visualization is useful in both theory and implementation work."]}]
    },
    "linear-algebra-for-ml": {
        "title": "Linear Algebra for ML",
        "category": "Math and Modeling",
        "intro": "Linear algebra gives the mathematical language for machine learning. Concepts like vectors, matrices, and matrix operations are used throughout ML models and computations.",
        "definition": "Linear algebra for ML refers to the use of vectors, matrices, and related operations in representing data and performing model calculations.",
        "formula": "Data matrix X and parameter vector w are basic ML forms",
        "flow": ["Represent data as vectors and matrices", "Apply algebraic operations", "Use results in model training", "Interpret model computations"],
        "algorithm": ["Store features in matrix form", "Represent weights or parameters as vectors", "Apply multiplication and transformations", "Use the output in prediction or optimization"],
        "example": ["A dataset becomes a matrix where rows are examples and columns are features.", "Weight values in regression can be stored in vector form."],
        "codeExample": "import numpy as np\nX = np.array([[1, 2], [3, 4]])\nw = np.array([0.5, 1.0])\nprint(X @ w)",
        "advantages": ["Provides compact and powerful ML representation.", "Supports efficient numerical computation."],
        "limitations": ["Can feel abstract initially.", "Shape errors can confuse beginners."],
        "revision": ["Linear algebra uses vectors and matrices.", "Many ML formulas are written in matrix form.", "It helps in both theory and coding."],
        "examQuestions": ["Why is linear algebra important in ML?", "What is the role of matrices in ML?", "Give one use of vector representation in ML."],
        "sections": [{"heading": "How to study it", "points": ["First understand vectors and matrices clearly.", "Then learn simple operations like multiplication and transpose.", "Finally connect these ideas to ML models and code."]}]
    },
    "probability-for-prediction": {
        "title": "Probability for Prediction",
        "category": "Math and Modeling",
        "intro": "Probability for prediction means using likelihood and uncertainty to estimate future outcomes or class membership in machine learning.",
        "definition": "It is the use of probability concepts to support prediction and classification decisions under uncertainty.",
        "formula": "Probability helps estimate how likely an output or class is",
        "flow": ["Observe past data", "Estimate likelihood", "Compare possible outcomes", "Choose the most likely prediction"],
        "algorithm": ["Collect historical observations", "Estimate probability patterns from data", "Use those probabilities in the model", "Make a decision based on the most likely result"],
        "example": ["A classifier may predict that an email has 90% probability of being spam.", "A model may estimate the likelihood of passing based on past features."],
        "codeExample": "probabilities = [0.1, 0.9]\npredicted_class = probabilities.index(max(probabilities))\nprint(predicted_class)",
        "advantages": ["Supports confidence-based prediction.", "Useful in classification and uncertainty handling."],
        "limitations": ["Needs good data for meaningful estimates.", "Probability values may be poorly calibrated in weak models."],
        "revision": ["Prediction often uses probability estimates.", "Higher probability means stronger model confidence.", "This idea is important in classification."],
        "examQuestions": ["How is probability used in prediction?", "Why is probability useful in classification?", "Give one example of probability-based prediction."],
        "sections": [{"heading": "Connection with ML models", "points": ["Logistic regression and Naive Bayes use probability directly.", "Probability helps compare possible outputs.", "Students should connect math intuition with model behavior."]}]
    },
    "loss-functions": {
        "title": "Loss Functions",
        "category": "Math and Modeling",
        "intro": "A loss function measures how wrong a machine learning model's predictions are. Training aims to reduce this loss as much as possible.",
        "definition": "A loss function is a mathematical measure of prediction error used during model training.",
        "formula": "Lower loss means better prediction fit",
        "flow": ["Make a prediction", "Compare with actual value", "Measure error using loss", "Update the model to reduce loss"],
        "algorithm": ["Train the model on data", "Compute prediction and actual output difference", "Use a loss function to quantify the error", "Adjust parameters to reduce future loss"],
        "example": ["Linear regression often uses mean squared error.", "Classification models may use cross-entropy type losses."],
        "codeExample": "y_true = 10\ny_pred = 8\nloss = (y_true - y_pred) ** 2\nprint(loss)",
        "advantages": ["Gives a clear training objective.", "Supports optimization and improvement."],
        "limitations": ["Different problems need different loss functions.", "A low training loss does not always guarantee good generalization."],
        "revision": ["Loss measures prediction error.", "Training tries to minimize loss.", "Loss functions guide optimization."],
        "examQuestions": ["What is a loss function?", "Why is loss important in ML?", "Give one example of a loss function."],
        "sections": [{"heading": "Why students must know this", "points": ["Loss explains how models learn.", "It connects mathematics with practical training.", "This topic appears in regression, classification, and deep learning discussions."]}]
    },
    "linear-and-logistic-regression": {
        "title": "Linear and Logistic Regression",
        "category": "Algorithms",
        "intro": "Linear regression and logistic regression are two fundamental supervised learning algorithms. One is used for numeric prediction and the other for classification.",
        "definition": "Linear regression predicts continuous values, while logistic regression predicts class probability and is used for classification.",
        "formula": "Linear: y = b0 + b1x | Logistic: sigmoid-based probability output",
        "flow": ["Check the type of output needed", "Choose linear regression for numeric output", "Choose logistic regression for class output", "Train and evaluate the model"],
        "algorithm": ["Identify whether the target is numeric or categorical", "Use linear regression for regression tasks", "Use logistic regression for classification tasks", "Compare performance and interpretation"],
        "example": ["House price prediction uses linear regression.", "Spam detection uses logistic regression."],
        "codeExample": "from sklearn.linear_model import LinearRegression, LogisticRegression\n\nlin = LinearRegression()\nlog = LogisticRegression()",
        "advantages": ["Both are simple and beginner-friendly.", "Useful as baseline models."],
        "limitations": ["Both may struggle on highly complex non-linear patterns.", "Students often confuse their use cases."],
        "revision": ["Linear regression -> number output.", "Logistic regression -> class probability.", "Both are supervised learning methods."],
        "examQuestions": ["Differentiate linear and logistic regression.", "When is linear regression used?", "Why is logistic regression used in classification?"],
        "sections": [{"heading": "Quick comparison", "points": ["Linear regression predicts continuous values.", "Logistic regression predicts probabilities for classes.", "Their core difference is the type of output they handle."]}]
    },
    "knn-and-svm": {
        "title": "KNN and SVM",
        "category": "Algorithms",
        "intro": "KNN and SVM are two important classification methods with very different working styles. KNN uses nearby examples, while SVM uses a separating boundary.",
        "definition": "KNN predicts using nearest neighbors, while SVM predicts using a maximum-margin boundary between classes.",
        "formula": "KNN -> distance-based voting | SVM -> margin-based separation",
        "flow": ["Choose the algorithm", "Understand how it classifies data", "Compare strengths and limitations", "Select based on the problem type"],
        "algorithm": ["For KNN, store training data and measure distances to new points", "For SVM, learn the best separating boundary during training", "Compare prediction logic", "Choose the model based on dataset nature and scale"],
        "example": ["KNN can classify a new student record by looking at similar records.", "SVM can separate spam and non-spam emails using a boundary."],
        "codeExample": "from sklearn.neighbors import KNeighborsClassifier\nfrom sklearn.svm import SVC\n\nknn = KNeighborsClassifier(n_neighbors=3)\nsvm = SVC()",
        "advantages": ["Shows two different ways of classification.", "Good for comparison-based learning."],
        "limitations": ["KNN can be slow on large datasets.", "SVM can be harder to explain mathematically."],
        "revision": ["KNN uses nearest data points.", "SVM uses maximum margin separation.", "Both are common classification methods."],
        "examQuestions": ["Differentiate KNN and SVM.", "When is KNN preferred?", "Why is SVM considered a strong classifier?"],
        "sections": [{"heading": "Comparison idea", "points": ["KNN is instance-based and simple to imagine.", "SVM learns a boundary during training.", "Students should compare their speed, intuition, and scalability."]}]
    },
    "model-evaluation": {
        "title": "Model Evaluation",
        "category": "Projects",
        "intro": "Model evaluation is the process of checking how well a trained machine learning model performs on data. It helps determine whether the model is reliable and useful.",
        "definition": "Model evaluation means measuring the quality of predictions using suitable metrics and testing methods.",
        "formula": "Model output + metric + test method -> evaluation result",
        "flow": ["Train the model", "Test on evaluation data", "Choose suitable metrics", "Interpret strengths and weaknesses"],
        "algorithm": ["Prepare train and test data", "Train the model", "Generate predictions on test data", "Measure performance using suitable metrics"],
        "example": ["A classifier may be evaluated using accuracy and confusion matrix.", "A regression model may be evaluated using error-based metrics."],
        "codeExample": "from sklearn.metrics import accuracy_score\nprint(accuracy_score(y_true, y_pred))",
        "advantages": ["Shows whether the model is useful.", "Helps compare and improve models."],
        "limitations": ["Wrong metric can give wrong interpretation.", "One metric alone is often not enough."],
        "revision": ["Evaluation checks model quality.", "Different tasks need different metrics.", "Evaluation is essential before trusting a model."],
        "examQuestions": ["What is model evaluation?", "Why are metrics important in ML?", "Name common evaluation measures."],
        "sections": [{"heading": "What students should remember", "points": ["Choose metrics according to the problem type.", "Check both performance and errors.", "Evaluation must come before final conclusion or deployment."]}]
    },
    "simple-prediction-project": {
        "title": "Simple Prediction Project",
        "category": "Practice and Projects",
        "intro": "A simple prediction project helps students apply machine learning concepts in a complete but manageable way. It is ideal for beginner practice.",
        "definition": "A simple prediction project is a small ML project where a model is trained to predict an output from input features.",
        "formula": "Problem + data + model + result = beginner ML project",
        "flow": ["Choose a simple problem", "Collect or load the dataset", "Train a suitable model", "Check and explain the prediction result"],
        "algorithm": ["Define a clear prediction problem", "Prepare the dataset and features", "Train a beginner-friendly model such as linear regression or decision tree", "Evaluate the result and explain the output"],
        "example": ["Predicting marks from study hours.", "Predicting house price from area and rooms."],
        "codeExample": "from sklearn.linear_model import LinearRegression\nmodel = LinearRegression()\nmodel.fit(X_train, y_train)\nprint(model.predict(X_test))",
        "advantages": ["Builds confidence through practice.", "Connects theory with implementation."],
        "limitations": ["Small projects may oversimplify real-world complexity.", "Results depend on data quality and proper explanation."],
        "revision": ["A simple project should have clear problem, data, model, and result.", "Choose beginner-friendly datasets and algorithms.", "Always explain the result clearly."],
        "examQuestions": ["What are the stages of a simple ML prediction project?", "Why are mini projects useful for ML learning?", "Give one example of a simple prediction project."],
        "sections": [{"heading": "How students should build it", "points": ["Keep the problem small and clear.", "Use a simple algorithm first.", "Explain each step rather than only showing output."]}]
    },
    "revision-questions": {
        "title": "Revision Questions",
        "category": "Practice",
        "intro": "Revision questions help students recall concepts quickly and prepare for exams. They are used to test understanding after studying the notes.",
        "definition": "Revision questions are short practice prompts used for self-checking and exam preparation.",
        "formula": "Study -> recall -> answer -> revise weak points",
        "flow": ["Read the topic", "Attempt short questions", "Check gaps in understanding", "Revise the weak areas"],
        "algorithm": ["Study one topic carefully", "Write short answers without seeing the note", "Compare your answer with the topic explanation", "Revise the points you missed"],
        "example": ["Define supervised learning.", "Differentiate precision and recall.", "Write the steps of linear regression."],
        "codeExample": "# Revision questions are theory-based practice items\nquestions = ['Define ML', 'What is KNN?']\nprint(questions)",
        "advantages": ["Improves recall and exam readiness.", "Shows weak topics quickly."],
        "limitations": ["Only asking questions is not enough without revision.", "Students may memorize answers without concept clarity if used poorly."],
        "revision": ["Revision questions test recall.", "They help find weak areas.", "They should be used after studying notes properly."],
        "examQuestions": ["Why are revision questions important?", "How should students use revision questions effectively?"],
        "sections": [{"heading": "Best use of revision questions", "points": ["Attempt them after finishing the topic note.", "Write answers in your own words.", "Use mistakes to guide the next revision session."]}]
    }
})

TOPIC_ALIASES = {
    "matrix-operations": "vectors-and-matrices",
    "learning-paradigms": "learning-paradigms",
    "optimization-basics": "gradient-descent",
    "gradient-intuition": "gradient-descent",
    "svm": "svm",
    "case-study-learning": "case-study-learning",
    "data-cleaning": "data-cleaning",
    "linear-algebra-for-ml": "linear-algebra-for-ml",
    "probability-for-prediction": "probability-for-prediction",
    "loss-functions": "loss-functions",
    "linear-and-logistic-regression": "linear-and-logistic-regression",
    "knn-and-svm": "knn-and-svm",
    "model-evaluation": "model-evaluation",
    "simple-prediction-project": "simple-prediction-project",
    "revision-questions": "revision-questions",
    "pipeline-thinking": "model-evaluation",
    "optimization-methods": "gradient-descent",
    "generalization-concepts": "bias-variance-tradeoff",
    "advanced-feature-selection": "feature-engineering-basics",
    "ensemble-methods": "decision-tree-and-random-forest",
    "kernel-methods": "svm",
    "dimensionality-reduction": "clustering-and-pca",
    "probabilistic-models": "naive-bayes",
    "error-analysis": "model-evaluation",
    "hyperparameter-tuning": "bias-variance-tradeoff",
    "model-selection-strategies": "model-evaluation",
    "experiment-design": "case-study-learning",
    "reading-ml-papers": "case-study-learning",
    "problem-formulation": "simple-prediction-project",
    "experimental-workflow": "case-study-learning",
    "thesis-or-capstone-direction": "simple-prediction-project",
    "project-presentation": "simple-prediction-project",
    "mini-app-integration": "model-evaluation",
    "statistical-learning-view": "bias-variance-tradeoff"
}

FULL_TOPIC_NOTES.update({
    "model-accuracy": {
        "title": "Model Accuracy",
        "category": "Evaluation",
        "intro": "Model accuracy is one of the simplest evaluation measures in machine learning. It shows how many predictions were correct out of the total predictions made.",
        "definition": "Accuracy is the ratio of correct predictions to total predictions.",
        "formula": "Accuracy = correct predictions / total predictions",
        "flow": ["Count total predictions", "Count correct predictions", "Divide correct by total", "Interpret the result"],
        "algorithm": ["Test the model on known data", "Compare predicted output with actual output", "Count the number of correct predictions", "Calculate the accuracy score"],
        "example": ["If 90 out of 100 predictions are correct, the accuracy is 90%.", "Accuracy is commonly used in beginner classification examples."],
        "codeExample": "from sklearn.metrics import accuracy_score\nprint(accuracy_score(y_true, y_pred))",
        "advantages": ["Very simple to understand.", "Useful for balanced and beginner-level tasks."],
        "limitations": ["Can be misleading on imbalanced datasets.", "Should not be used alone for all classification problems."],
        "revision": ["Accuracy measures overall correctness.", "It is easy but not always sufficient.", "Use precision and recall when class imbalance matters."],
        "examQuestions": ["Define model accuracy.", "Write the formula for accuracy.", "Why can accuracy be misleading sometimes?"],
        "sections": [{"heading": "When to use it carefully", "points": ["Accuracy works better when classes are balanced.", "In medical or fraud problems, precision and recall may be more important.", "Students should not depend only on accuracy in advanced evaluation."]}]
    },
    "learning-paradigms": {
        "title": "Learning Paradigms",
        "category": "Foundations",
        "intro": "Learning paradigms are the major ways in which machine learning systems learn from data or interaction. They provide the big-picture classification of ML methods.",
        "definition": "A learning paradigm is a general approach that defines how a machine learning model receives information and improves its behavior.",
        "formula": "Input style + feedback style -> learning paradigm",
        "flow": ["Identify type of data", "Check whether labels or rewards exist", "Choose the learning approach", "Study methods inside that approach"],
        "algorithm": ["Ask whether data is labeled or unlabeled", "Check if an agent learns by reward", "Map the problem to supervised, unsupervised, or reinforcement learning", "Choose suitable algorithms from that paradigm"],
        "example": ["Supervised learning uses labels.", "Unsupervised learning uses unlabeled data.", "Reinforcement learning uses reward and penalty."],
        "codeExample": "# Learning paradigms are a conceptual topic\nparadigms = ['supervised', 'unsupervised', 'reinforcement']\nprint(paradigms)",
        "advantages": ["Gives a structured view of ML.", "Helps students organize the subject clearly."],
        "limitations": ["Conceptual only, so students may skip examples if not careful.", "Needs comparison with real tasks for better clarity."],
        "revision": ["Supervised, unsupervised, and reinforcement are major paradigms.", "Paradigms differ in how learning information is provided.", "Understanding paradigms helps in choosing algorithms."],
        "examQuestions": ["What are learning paradigms?", "Name the major learning paradigms in ML.", "Differentiate supervised and unsupervised learning."],
        "sections": [{"heading": "Why this topic is important", "points": ["It gives the overall structure of machine learning.", "Many later topics fit under one of these paradigms.", "Students can answer many theory questions better after understanding paradigms."]}]
    },
    "bias-variance-tradeoff": {
        "title": "Bias-Variance Tradeoff",
        "category": "Foundations",
        "intro": "The bias-variance tradeoff explains the balance between a model being too simple and a model being too sensitive to training data. It is central to understanding model quality.",
        "definition": "Bias is error due to oversimplified assumptions, while variance is error due to high sensitivity to training data. The tradeoff is the balance between them.",
        "formula": "High bias -> underfitting | High variance -> overfitting",
        "flow": ["Choose a model", "Observe whether it is too simple or too complex", "Measure training and test behavior", "Balance bias and variance"],
        "algorithm": ["Train the model", "Check training and test performance", "If both are poor, bias may be high", "If training is strong but test is weak, variance may be high"],
        "example": ["A very simple line for complex data may show high bias.", "A very deep tree on small data may show high variance."],
        "codeExample": "# Bias-variance tradeoff is explained conceptually\nprint('High bias -> underfitting')\nprint('High variance -> overfitting')",
        "advantages": ["Helps diagnose model behavior.", "Useful in tuning and model selection."],
        "limitations": ["Can feel abstract without examples.", "Needs connection with overfitting and underfitting."],
        "revision": ["High bias means too simple.", "High variance means too sensitive.", "Good models balance both."],
        "examQuestions": ["What is bias-variance tradeoff?", "How is it related to overfitting and underfitting?", "Give one example of high variance."],
        "sections": [{"heading": "Why students should know it", "points": ["This concept appears in theory, viva, and practical ML tuning.", "It explains why model complexity matters.", "It helps connect errors with real training behavior."]}]
    },
    "feature-engineering-basics": {
        "title": "Feature Engineering Basics",
        "category": "Foundations",
        "intro": "Feature engineering means creating, selecting, or transforming input variables so that a machine learning model can learn more effectively from data.",
        "definition": "Feature engineering is the process of improving model inputs by selecting, creating, or transforming useful features.",
        "formula": "Raw inputs -> better features -> stronger model learning",
        "flow": ["Study raw data", "Identify weak and strong input columns", "Create or transform features", "Train the model with improved inputs"],
        "algorithm": ["Understand the problem clearly", "Choose the most useful columns", "Create new combined or transformed features if needed", "Evaluate whether the new features improve the model"],
        "example": ["From date of birth, create age as a feature.", "From study hours and attendance, create a consistency score."],
        "codeExample": "import pandas as pd\nframe = pd.DataFrame({'study_hours': [2, 4], 'attendance': [60, 90]})\nframe['consistency_score'] = frame['study_hours'] * frame['attendance']\nprint(frame)",
        "advantages": ["Can improve model quality significantly.", "Helps convert raw data into meaningful inputs."],
        "limitations": ["Needs domain understanding and experimentation.", "Bad engineered features may confuse the model."],
        "revision": ["Feature engineering improves inputs.", "Good features can improve accuracy.", "It is different from only choosing an algorithm."],
        "examQuestions": ["What is feature engineering?", "Why is feature engineering important?", "Give one example of engineered feature."],
        "sections": [{"heading": "Feature engineering vs feature selection", "points": ["Feature selection chooses useful existing features.", "Feature engineering creates or transforms features.", "Both aim to improve the information given to the model."]}]
    },
    "probability-distributions": {
        "title": "Probability Distributions",
        "category": "Math for ML",
        "intro": "A probability distribution describes how values of a random variable are spread and how likely different outcomes are. It is useful in statistics and machine learning modeling.",
        "definition": "A probability distribution is a mathematical description of how probabilities are assigned to possible values of a variable.",
        "formula": "Distribution shows value behavior and likelihood across outcomes",
        "flow": ["Define the variable", "Observe possible values", "Assign or estimate probabilities", "Study the pattern of spread"],
        "algorithm": ["Choose the random variable", "Study how values appear in data", "Estimate the frequency or probability of outcomes", "Compare the pattern with a known distribution if needed"],
        "example": ["Marks in a class may roughly follow a spread around the average.", "Some ML models assume data behaves in a certain distribution."],
        "codeExample": "import numpy as np\nsamples = np.random.normal(loc=0, scale=1, size=5)\nprint(samples)",
        "advantages": ["Helps model uncertainty and data behavior.", "Supports probabilistic reasoning in ML."],
        "limitations": ["Can be abstract for beginners.", "Real data may not perfectly match ideal distributions."],
        "revision": ["A distribution describes spread and probability.", "It helps in statistical modeling.", "Normal distribution is a common example."],
        "examQuestions": ["What is a probability distribution?", "Why are distributions useful in ML?", "Give one example of a common distribution."],
        "sections": [{"heading": "Why this topic matters", "points": ["It supports understanding of noise, uncertainty, and probabilistic models.", "Many statistical ML methods use distribution assumptions.", "Students should learn the intuition even before advanced derivations."]}]
    },
    "svm": {
        "title": "SVM",
        "category": "Algorithm",
        "intro": "SVM stands for Support Vector Machine. It is a classification algorithm that tries to separate classes using the best possible boundary with the largest margin.",
        "definition": "SVM is a supervised learning algorithm that finds a decision boundary with maximum separation between classes.",
        "formula": "Best boundary = hyperplane with maximum margin",
        "flow": ["Represent training points", "Find separating boundary", "Maximize margin", "Classify new points"],
        "algorithm": ["Use labeled training data", "Search for a boundary that separates classes", "Choose the boundary with maximum margin", "Use support vectors to define the decision surface"],
        "example": ["Classifying spam and non-spam emails.", "Classifying patients into disease and non-disease classes."],
        "codeExample": "from sklearn.svm import SVC\nmodel = SVC(kernel='rbf')\nmodel.fit(X_train, y_train)\nprint(model.predict(X_test))",
        "advantages": ["Works well in high-dimensional spaces.", "Strong classification performance."],
        "limitations": ["Can be harder to explain.", "Can be slower on very large datasets."],
        "revision": ["SVM means Support Vector Machine.", "It uses maximum margin separation.", "Support vectors are key training points."],
        "examQuestions": ["What is SVM?", "What are support vectors?", "Why is margin important in SVM?"],
        "sections": [{"heading": "Short study note", "points": ["SVM is best understood as a strong separating boundary method.", "It works for classification and can use kernels for non-linear cases.", "Students should learn the idea of support vectors and margin clearly."]}]
    }
})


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


def load_list_store(path: Path) -> list:
    if not path.exists():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []

    return data if isinstance(data, list) else []


def save_list_store(path: Path, items: list) -> None:
    path.write_text(json.dumps(items, indent=2), encoding="utf-8")


def append_store_item(path: Path, item: dict) -> None:
    store = load_list_store(path)
    store.append(item)
    save_list_store(path, store)


def replace_store_item(path: Path, item: dict, item_id: str, id_field: str = "paperId") -> None:
    store = load_list_store(path)
    replaced = False
    for index, existing in enumerate(store):
        if str(existing.get(id_field, "")) == str(item_id):
            store[index] = item
            replaced = True
            break
    if not replaced:
        store.append(item)
    save_list_store(path, store)


def ensure_uploads_dir() -> None:
    UPLOADS_DIR.mkdir(exist_ok=True)


def syllabus_key(email: str, level: str) -> str:
    return f"{email.strip().lower()}::{level.strip()}"


def enriched_modules(level: str) -> list[dict]:
    modules = []
    for index, module in enumerate(DEFAULT_SYLLABUS[level], start=1):
        meta = SYLLABUS_MODULE_META.get(module["title"], {})
        modules.append({
            **module,
            "sequence": index,
            "goal": meta.get("goal", "Study this module in order and connect it with the next topics."),
            "outcomes": meta.get("outcomes", [
                "Understand the main ideas in this module.",
                "Revise the listed topics with examples.",
                "Prepare for practice and exam questions.",
            ]),
            "weeks": meta.get("weeks", f"Module {index}"),
        })
    return modules


def syllabus_payload(level: str, email: str = "") -> dict:
    store = load_syllabus_store()
    custom_entry = store.get(syllabus_key(email, level)) if email else None

    return {
        "level": level,
        "defaultModules": enriched_modules(level),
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
        "intro": f"{title} is explained here in a book-like study format so that a student can learn the topic directly from the app without depending on scattered notes. This note covers meaning, working process, practical understanding, revision points, and exam preparation.",
        "definition": f"{title} is an important machine learning topic that should be understood through its meaning, purpose, working steps, and practical use in solving data-related problems.",
        "formula": "Focus on the main rule, relationship, working idea, or process used in this topic.",
        "flow": [
            "Begin with the meaning of the topic",
            "Understand the working logic step by step",
            "Connect the topic with one practical machine learning use",
            "Revise the topic in short exam-ready form"
        ],
        "algorithm": [
            f"Start with the basic meaning of {title}.",
            f"Break {title} into clear logical steps instead of memorizing only a one-line definition.",
            f"Relate {title} to one machine learning task, use case, or workflow.",
            f"Revise the important steps, example, and code flow once before exam practice."
        ],
        "example": [
            f"Study {title} with one real data example or student-friendly case.",
            f"Relate {title} to prediction, classification, grouping, optimization, or analysis depending on the topic."
        ],
        "codeExample": f"# {title}\n# Simple placeholder code example\nprint('Learning {title}')",
        "advantages": [
            f"Helps build clear understanding of {title}.",
            "Useful in exams, interviews, revision, and project work."
        ],
        "limitations": [
            "Needs example-based study for deeper clarity.",
            "Should be revised together with related topics and comparisons."
        ],
        "examQuestions": [
            f"Define {title}.",
            f"Explain {title} with one example.",
            f"Write a short note on {title}.",
            f"Explain the working of {title} in simple steps."
        ],
        "sections": [
            {
                "heading": "Basic idea",
                "points": [
                    f"{title} should first be understood in simple and clear language.",
                    f"It is useful in machine learning because it supports understanding, prediction, analysis, or model behavior depending on the problem.",
                    f"This topic becomes much easier when studied with one example and one practical use case."
                ]
            },
            {
                "heading": "Working explanation",
                "points": [
                    f"Begin by defining {title} in one or two lines in your own words.",
                    "Then explain how it works step by step instead of writing only a short headline.",
                    "After that, connect it to one real-world example and one short code flow."
                ]
            },
            {
                "heading": "Why it matters",
                "points": [
                    f"{title} is useful for concept building and proper topic understanding.",
                    "It helps students connect theory with practical machine learning applications.",
                    "It is important for revision, exam answers, interviews, and small projects."
                ]
            },
            {
                "heading": "How to prepare this topic",
                "points": [
                    f"Write the definition of {title} in simple language.",
                    "Revise one worked example and one use case.",
                    "Practice writing 3 to 5 exam-ready points about the topic."
                ]
            }
        ],
        "revision": [
            f"Know the meaning of {title}.",
            f"Know the working steps of {title}.",
            f"Know one example and one practical use of {title}.",
            f"Know where {title} fits in machine learning.",
            f"Be able to write a short answer on {title} without looking at notes."
        ]
    }


def structured_topic_details(slug: str, title: str) -> dict:
    specific = {
        "linear-regression": {
            "definition": "Linear regression is a supervised learning algorithm used to predict a continuous value by fitting a linear relationship between input and output.",
            "formula": "y = b0 + b1x",
            "flow": ["Take input data", "Fit best line", "Measure error", "Predict continuous output"],
            "algorithm": ["Collect training data", "Fit the best straight line", "Calculate prediction error", "Use the model to predict a continuous value"],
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
            "algorithm": ["Take labeled training data", "Compute weighted sum of inputs", "Apply sigmoid function", "Classify the output using probability"],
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
            "algorithm": ["Select the best feature", "Split the dataset based on that feature", "Repeat splitting for each branch", "Stop when a leaf node gives final output"],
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
            "algorithm": ["Choose the value of K", "Measure distance from the new point", "Find the nearest neighbors", "Predict using majority vote or average"],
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
            "algorithm": ["Map the training data points", "Find the separating hyperplane", "Maximize the margin", "Use the boundary to classify new points"],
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
            "algorithm": ["Take actual labels and predicted labels", "Count TP, TN, FP, and FN", "Place the values in matrix form", "Use them to calculate metrics"],
            "example": ["Spam detection evaluation.", "Disease prediction evaluation."],
            "codeExample": "from sklearn.metrics import confusion_matrix\n\ncm = confusion_matrix(y_true, y_pred)\nprint(cm)",
            "advantages": ["Shows exact model mistakes.", "Helps derive precision and recall."],
            "limitations": ["Mostly useful for classification only.", "Can be harder to interpret in multi-class settings."],
            "examQuestions": ["What is a confusion matrix?", "Define TP, TN, FP, FN.", "How is precision derived from confusion matrix values?"]
        },
        "regression-models": {
            "definition": "Regression models are machine learning models used to predict continuous numeric values such as price, marks, temperature, or sales.",
            "formula": "A regression model learns the relationship between input features and a continuous output variable.",
            "flow": ["Collect input-output data", "Choose a regression model", "Train the model on data", "Predict a continuous value"],
            "algorithm": ["Take the dataset with input features and numeric output", "Choose a suitable regression method such as linear regression", "Train the model to learn the relationship", "Use the trained model to predict unknown continuous values"],
            "example": ["Predicting house price using area and location.", "Predicting student marks from study hours and attendance."],
            "codeExample": "from sklearn.linear_model import LinearRegression\n\nmodel = LinearRegression()\nmodel.fit(X_train, y_train)\ny_pred = model.predict(X_test)\nprint(y_pred)",
            "advantages": ["Useful for predicting numeric values.", "Easy to understand in simple cases.", "Widely used in basic ML learning."],
            "limitations": ["Not every real-world relationship is simple.", "Model quality depends on input features and data quality."],
            "examQuestions": ["What are regression models?", "Why are regression models used in machine learning?", "Give one example of a regression problem."],
            "sections": [
                {
                    "heading": "What are regression models",
                    "points": [
                        "Regression models belong to supervised learning.",
                        "They are used when the output is a number rather than a category.",
                        "The model learns from past examples and predicts a future numeric value."
                    ]
                },
                {
                    "heading": "How they work",
                    "points": [
                        "The model receives input variables called features.",
                        "It studies how those features are connected to a numeric target.",
                        "After training, it uses that learned relationship to make new predictions."
                    ]
                },
                {
                    "heading": "Why students should study this first",
                    "points": [
                        "Regression models are among the easiest ML models to understand.",
                        "They help in learning the basics of training, prediction, and error measurement.",
                        "They create a strong base for more advanced algorithms."
                    ]
                }
            ],
            "revision": [
                "Regression predicts a continuous value.",
                "It uses labeled training data.",
                "Linear regression is a common example.",
                "Outputs are numbers, not class labels."
            ]
        },
        "clustering-methods": {
            "definition": "Clustering methods are unsupervised learning techniques used to group similar data points together without using labeled outputs.",
            "formula": "The goal is to place similar items in the same cluster and dissimilar items in different clusters.",
            "flow": ["Take unlabeled data", "Measure similarity or distance", "Group similar points", "Interpret the clusters"],
            "algorithm": ["Start with unlabeled data", "Choose a clustering technique such as K-means", "Group data points based on similarity", "Analyze the meaning of each cluster"],
            "example": ["Grouping customers based on buying behavior.", "Grouping students by learning performance patterns."],
            "codeExample": "from sklearn.cluster import KMeans\n\nmodel = KMeans(n_clusters=3, random_state=42)\nmodel.fit(X)\nlabels = model.labels_\nprint(labels)",
            "advantages": ["Useful when class labels are not available.", "Helps discover hidden patterns in data."],
            "limitations": ["Cluster meaning may not always be obvious.", "Results depend on distance measure and parameter choice."],
            "examQuestions": ["What are clustering methods?", "Why is clustering considered unsupervised learning?", "Give one example of clustering use."],
            "sections": [
                {
                    "heading": "Main idea",
                    "points": [
                        "Clustering is used to divide data into groups.",
                        "Points inside one group should be similar to each other.",
                        "No target label is given during training."
                    ]
                },
                {
                    "heading": "Use in machine learning",
                    "points": [
                        "Clustering is helpful in data exploration.",
                        "It is used in customer segmentation, image grouping, and pattern discovery.",
                        "It helps understand data before building prediction models."
                    ]
                }
            ],
            "revision": [
                "Clustering is unsupervised learning.",
                "It groups similar data points.",
                "K-means is a common clustering algorithm."
            ]
        }
    }

    generic = {
        "definition": f"{title} is a machine learning topic that should be understood through meaning, use case, algorithm steps, and example.",
        "formula": "Revise the core concept or rule connected to this topic.",
        "flow": ["Learn definition", "Understand use", "See example", "Revise key points"],
        "algorithm": ["Read the concept", "Understand the main steps", "See one example", "Revise the output and use case"],
        "example": [f"Use one simple example to explain {title}."],
        "codeExample": f"# {title}\n# Use this area for a short worked example\nprint('{title}')",
        "advantages": [f"Helps understand {title} clearly.", "Useful for exams and revision."],
        "limitations": ["Needs example-based study.", "Should be compared with related topics."],
        "examQuestions": [f"Define {title}.", f"Explain {title} with an example."],
        "sections": [
            {
                "heading": "Meaning",
                "points": [
                    f"{title} should be understood first in simple words.",
                    f"This topic is important because it connects with machine learning understanding and application.",
                    f"A clear example makes {title} much easier to remember."
                ]
            },
            {
                "heading": "Working idea",
                "points": [
                    f"Study how {title} works step by step instead of memorizing only one definition.",
                    "Focus on where it is used and what kind of output it gives.",
                    "Relate the concept with one algorithm or process if possible."
                ]
            },
            {
                "heading": "Study note",
                "points": [
                    f"Write a short definition of {title}.",
                    "Add one example and one use case.",
                    "Revise the algorithm steps and code flow once."
                ]
            }
        ],
        "revision": [
            f"Know the definition of {title}.",
            f"Know one use of {title}.",
            f"Know one example related to {title}.",
            f"Know the basic working steps of {title}."
        ]
    }

    return specific.get(slug, generic)


def topic_prerequisites(title: str) -> list[str]:
    lowered = title.lower()
    if any(term in lowered for term in ["regression", "svm", "knn", "tree", "bayes", "clustering", "pca"]):
        return [
            "Basic idea of data, features, and target output.",
            "Simple understanding of supervised or unsupervised learning.",
            "Willingness to learn with one example and one small dataset."
        ]
    if any(term in lowered for term in ["probability", "variance", "matrix", "algebra", "loss", "gradient"]):
        return [
            "Basic comfort with numbers and simple formulas.",
            "Understanding of why math is used in machine learning.",
            "Read examples slowly instead of memorizing formulas alone."
        ]
    return [
        "Basic understanding of machine learning meaning.",
        "Read one example carefully before moving to exam questions.",
        "Revise key terms while studying the topic."
    ]


def topic_applications(title: str, details: dict) -> list[str]:
    examples = list(details.get("example", []))
    applications = []
    for example in examples[:3]:
        applications.append(example)
    if not applications:
        applications = [
            f"{title} is used while solving machine learning problems in projects and practice.",
            f"{title} helps students understand how ML concepts are used in real situations.",
        ]
    return applications


def topic_exam_writing_points(title: str, details: dict) -> list[str]:
    formula = details.get("formula", "")
    flow = details.get("flow", [])
    points = [
        f"Start by defining {title} in simple and direct words.",
        f"Explain the purpose of {title} in machine learning.",
    ]
    if formula:
        points.append(f"Write the main formula, rule, or central idea: {formula}")
    if flow:
        points.append(f"Write the working in steps, such as: {', '.join(flow[:3])}.")
    points.append(f"Add one practical example related to {title}.")
    return points


def normalize_note_level(level: str | None) -> str:
    normalized = (level or "").strip().lower()
    if normalized in {"ug", "bsc", "b.tech", "btech"}:
        return "bsc"
    if normalized in {"pg", "msc", "m.tech", "mtech"}:
        return "msc"
    return "bsc"


def sentences_from_items(items: list[str], fallback: str) -> str:
    clean_items = [item.strip().rstrip(".") for item in items if item and item.strip()]
    if not clean_items:
        return fallback
    if len(clean_items) == 1:
        return clean_items[0] + "."
    return ", ".join(clean_items[:-1]) + ", and " + clean_items[-1] + "."


def topic_paragraph_sections(topic: dict, note_level: str = "bsc") -> list[dict]:
    title = topic.get("title", "Machine Learning Topic")
    definition = topic.get("definition", "")
    formula = topic.get("formula", "")
    flow = topic.get("flow", [])
    algorithm = topic.get("algorithm", [])
    examples = topic.get("example", [])
    advantages = topic.get("advantages", [])
    limitations = topic.get("limitations", [])
    exam_questions = topic.get("examQuestions", [])
    prerequisites = topic_prerequisites(title)
    level_label = "BSc/BTech" if note_level == "bsc" else "MSc/MTech"
    depth_line = (
        "The note should build strong conceptual clarity with simple but complete explanation."
        if note_level == "bsc"
        else "The note should go beyond a basic definition and connect theory, assumptions, interpretation, and academic discussion."
    )
    exam_depth_line = (
        "For undergraduate study, the student should focus on definition, steps, example, and direct applications."
        if note_level == "bsc"
        else "For postgraduate study, the student should also relate the topic to model behavior, evaluation, assumptions, and comparative understanding."
    )

    study_paragraph = (
        f"{title} should be studied as a concept, not only as a heading. This note is written in a {level_label} style. "
        f"The student should first understand the direct meaning of the topic, then connect it with its role in machine learning, and finally learn how to explain it in exam language. "
        f"{definition or f'{title} is important in machine learning because it supports data understanding, model building, or evaluation.'}"
    )

    prerequisite_paragraph = (
        f"Before studying {title}, the learner should be comfortable with {sentences_from_items(prerequisites, 'basic machine learning ideas')}"
        f" This preparation helps the student understand the topic more deeply instead of memorizing isolated points. {depth_line}"
    )

    working_paragraph = (
        f"The working idea of {title} should be read step by step. "
        f"In practical understanding, the learner should follow this flow: {sentences_from_items(flow, f'study the main logic of {title} carefully')}"
        f" If the topic contains a formula or rule, it should be understood with meaning, not copied without interpretation."
    )

    algorithm_paragraph = (
        f"When writing the process of {title}, the student should describe it in sequence. "
        f"A good explanation can be built from these steps: {sentences_from_items(algorithm, f'explain the main steps of {title} clearly')}"
        f" This is important for {level_label} students because exam answers are stronger when the steps are logically ordered."
    )

    example_paragraph = (
        f"The best way to understand {title} is to connect it to real use. "
        f"Useful examples include {sentences_from_items(examples, f'one practical use case of {title}')}"
        f" A student should be able to explain at least one such example without looking at notes."
    )

    strengths_paragraph = (
        f"The strengths of {title} should be studied along with its limits. "
        f"Its advantages include {sentences_from_items(advantages, f'clear usefulness in machine learning')}"
        f" At the same time, its limitations include {sentences_from_items(limitations, f'the need for careful understanding and use')}"
    )

    exam_paragraph = (
        f"For exam preparation, the student should define {title}, explain its working, mention its formula or central rule"
        f"{' (' + formula + ')' if formula else ''}, and then write one example or application. "
        f"Good questions to practice are {sentences_from_items(exam_questions, f'one short note and one explanation question on {title}')}. {exam_depth_line}"
    )

    return [
        {
            "heading": "Detailed Explanation",
            "paragraphs": [study_paragraph, prerequisite_paragraph],
        },
        {
            "heading": "How It Works",
            "paragraphs": [working_paragraph, algorithm_paragraph],
        },
        {
            "heading": "Applications and Understanding",
            "paragraphs": [example_paragraph, strengths_paragraph],
        },
        {
            "heading": "Exam Preparation",
            "paragraphs": [exam_paragraph],
        },
    ]


def build_article_sections(topic: dict, note_level: str = "bsc") -> list[dict]:
    title = topic.get("title", "Machine Learning Topic")
    details = {
        "definition": topic.get("definition", ""),
        "formula": topic.get("formula", ""),
        "flow": topic.get("flow", []),
        "algorithm": topic.get("algorithm", []),
        "example": topic.get("example", []),
        "advantages": topic.get("advantages", []),
        "limitations": topic.get("limitations", []),
        "revision": topic.get("revision", []),
        "examQuestions": topic.get("examQuestions", []),
    }

    sections = [
        {
            "heading": "What to study in this topic",
            "points": [
                details["definition"] or f"Begin with the core meaning of {title}.",
                f"Understand why {title} is used in machine learning.",
                f"Focus on the workflow, example, and exam language related to {title}.",
            ],
        },
        {
            "heading": "Prerequisites",
            "points": topic_prerequisites(title),
        },
        {
            "heading": "How the topic works",
            "points": details["flow"] or [
                f"Study the working process of {title} step by step.",
                "Connect the topic with one simple use case.",
                "Understand the expected output after learning the topic.",
            ],
        },
        {
            "heading": "What to understand exactly",
            "points": details["algorithm"] or [
                f"Know the basic steps used in {title}.",
                f"Be able to explain {title} in sequence.",
                "Understand how the output is produced from the input.",
            ],
        },
        {
            "heading": "Applications and real understanding",
            "points": topic_applications(title, details),
        },
        {
            "heading": "How to write this topic in exam",
            "points": topic_exam_writing_points(title, details),
        },
    ]

    sections = topic_paragraph_sections(topic, note_level) + sections

    extra_sections = topic.get("sections", [])
    if extra_sections:
        sections.extend(extra_sections)
    return sections


def build_article_topic(topic: dict) -> dict:
    article_topic = dict(topic)
    note_level = normalize_note_level(topic.get("noteLevel"))
    article_topic["sections"] = build_article_sections(topic, note_level)
    article_topic["articleMode"] = True
    article_topic["noteLevel"] = note_level
    article_topic["studyChecklist"] = [
        f"Read the definition of {article_topic.get('title', 'the topic')}.",
        "Understand the working steps clearly.",
        "Revise one example and one use case.",
        "Practice one exam-style answer from the topic.",
    ]
    return article_topic


def topic_payload(slug: str, level: str | None = None) -> dict | None:
    resolved_slug = TOPIC_ALIASES.get(slug, slug)
    note_level = normalize_note_level(level)

    full_topic = FULL_TOPIC_NOTES.get(resolved_slug)
    if full_topic:
        topic = {"slug": slug, "noteLevel": note_level, **structured_topic_details(slug, full_topic["title"]), **full_topic}
        return build_article_topic(topic)

    topic = TOPIC_NOTES.get(resolved_slug)
    if topic:
        payload = {"slug": slug, "noteLevel": note_level, **structured_topic_details(slug, topic["title"]), **topic}
        return build_article_topic(payload)

    topic_name = all_syllabus_topics().get(slug) or all_syllabus_topics().get(resolved_slug)
    if not topic_name:
        return None

    payload = {
        "slug": slug,
        "noteLevel": note_level,
        **generated_topic_note(topic_name),
        **structured_topic_details(slug, topic_name),
    }
    return build_article_topic(payload)


def student_topic_from_text(text: str) -> str:
    lowered = text.lower()
    known_topics = sorted(all_syllabus_topics().items(), key=lambda item: len(item[1]), reverse=True)
    for _, title in known_topics:
        if title.lower() in lowered:
            return title
    return "Machine Learning"


def current_timestamp() -> int:
    return int(time.time())


def normalize_phone(value: str) -> str:
    digits = "".join(char for char in value if char.isdigit())
    return digits


def synthetic_email_from_phone(phone: str) -> str:
    return f"{phone}@phone.eduai.local"


def detect_tesseract_command() -> list[str] | None:
    candidates = []

    env_path = os.environ.get("TESSERACT_CMD", "").strip()
    if env_path:
        candidates.append(env_path)

    candidates.extend(
        [
            "tesseract",
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ]
    )

    for candidate in candidates:
        try:
            subprocess.run(
                [candidate, "--version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=8,
            )
            return [candidate]
        except Exception:
            continue

    return None


def ocr_engine_available() -> bool:
    return detect_tesseract_command() is not None


def tesseract_command() -> list[str]:
    command = detect_tesseract_command()
    if command:
        return command
    raise RuntimeError(
        "Tesseract OCR is not installed on this machine. Install Tesseract to evaluate handwritten image uploads."
    )


def prepare_image_for_ocr(file_path: Path) -> list[Path]:
    if Image is None:
        return [file_path]

    resampling = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
    variant_paths = []
    with Image.open(file_path) as img:
        aligned = ImageOps.exif_transpose(img)
        grayscale = aligned.convert("L")
        scale = 2 if max(grayscale.width, grayscale.height) < 2200 else 1
        widened = grayscale.resize(
            (
                max(1, grayscale.width * scale),
                max(1, grayscale.height * scale),
            ),
            resample=resampling,
        )
        contrasted = ImageOps.autocontrast(widened)
        smoothed = contrasted.filter(ImageFilter.MedianFilter(size=3))
        sharpened = smoothed.filter(ImageFilter.UnsharpMask(radius=1, percent=180, threshold=3))

        base_variant = file_path.with_name(f"{file_path.stem}_ocr_gray.png")
        sharpened.save(base_variant, format="PNG")
        variant_paths.append(base_variant)

        for suffix, threshold in (("soft", 150), ("mid", 175), ("hard", 200)):
            binary_variant = sharpened.point(lambda pixel, limit=threshold: 255 if pixel > limit else 0)
            variant_path = file_path.with_name(f"{file_path.stem}_ocr_{suffix}.png")
            binary_variant.save(variant_path, format="PNG")
            variant_paths.append(variant_path)
    return variant_paths


def run_tesseract_ocr(file_path: Path, psm: str = "6") -> str:
    command = tesseract_command()
    try:
        process = subprocess.run(
            command + [str(file_path), "stdout", "-l", "eng", "--oem", "1", "--psm", psm],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=60,
        )
    except subprocess.CalledProcessError as exc:
        stderr_text = exc.stderr.decode("utf-8", errors="replace").strip() if exc.stderr else ""
        raise RuntimeError(f"OCR failed while reading the image. {stderr_text}".strip())
    return process.stdout.decode("utf-8", errors="replace").strip()


def clean_extracted_text(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r", "").split("\n")]
    cleaned = []
    previous_blank = False
    for line in lines:
        compact = " ".join(line.split())
        if not compact:
            if not previous_blank:
                cleaned.append("")
            previous_blank = True
            continue
        cleaned.append(compact)
        previous_blank = False
    return "\n".join(cleaned).strip()


def extracted_text_score(text: str) -> int:
    normalized = clean_extracted_text(text)
    if not normalized:
        return 0
    words = normalized.split()
    alnum_chars = sum(1 for char in normalized if char.isalnum())
    long_words = sum(1 for word in words if len(word) >= 3)
    one_char_words = sum(1 for word in words if len(word) == 1)
    vowel_words = sum(1 for word in words if len(word) >= 3 and any(vowel in word.lower() for vowel in "aeiou"))
    weird_chars = sum(1 for char in normalized if char in "{}[]<>|~`_^*")
    punctuation_heavy_lines = 0
    for line in normalized.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        symbol_count = sum(1 for char in stripped if not char.isalnum() and not char.isspace())
        if symbol_count > max(3, len(stripped) // 3):
            punctuation_heavy_lines += 1
    return (
        (len(words) * 2)
        + alnum_chars
        + (long_words * 3)
        + (vowel_words * 4)
        - (one_char_words * 2)
        - (weird_chars * 3)
        - (punctuation_heavy_lines * 12)
    )


def best_text_candidate(candidates: list[str]) -> str:
    cleaned = [clean_extracted_text(text) for text in candidates if clean_extracted_text(text)]
    if not cleaned:
        return ""
    return max(cleaned, key=extracted_text_score)


def extract_text_from_image(file_path: Path) -> str:
    prepared_variants = prepare_image_for_ocr(file_path)
    variants = []
    for prepared in prepared_variants:
        for psm in ("3", "4", "6", "11"):
            try:
                candidate = clean_extracted_text(run_tesseract_ocr(prepared, psm))
                if candidate:
                    variants.append(candidate)
            except RuntimeError:
                continue

    prompt = (
        "Transcribe exactly the text visible in this image. "
        "Preserve question numbers, bullet labels, formulas, and line order as closely as possible. "
        "Do not summarize, explain, or correct the content. "
        "If a word is unclear, keep the closest visible reading instead of inventing new words."
    )
    for prepared in [file_path] + prepared_variants[:2]:
        try:
            gemini_text = gemini_transcribe_image(prepared, prompt)
            if gemini_text:
                variants.append(gemini_text)
        except Exception:
            continue

    return best_text_candidate(variants)


def extract_text_from_pdf(file_path: Path) -> str:
    if fitz is None:
        raise RuntimeError(
            "PDF OCR needs an additional PDF reader library on this machine. For now, upload a clear JPG or PNG, or install PyMuPDF support."
        )

    prompt = (
        "Transcribe exactly the text visible in this PDF. "
        "Preserve numbering, marks, formulas, and the order of the questions or answers. "
        "Do not summarize, explain, or rewrite the content."
    )
    try:
        gemini_pdf_text = gemini_transcribe_pdf(file_path, prompt)
        if extracted_text_score(gemini_pdf_text) >= 40:
            return gemini_pdf_text
    except Exception:
        pass

    page_texts = []
    with fitz.open(str(file_path)) as document:
        page_limit = min(len(document), 5)
        for page_index in range(page_limit):
            page = document.load_page(page_index)
            direct_text = clean_extracted_text(page.get_text("text"))
            if extracted_text_score(direct_text) >= 80:
                page_texts.append(f"[Page {page_index + 1}]\n{direct_text}")
                continue

            pixmap = page.get_pixmap(matrix=fitz.Matrix(4, 4), alpha=False)
            image_path = file_path.with_name(f"{file_path.stem}_page_{page_index + 1}.png")
            pixmap.save(str(image_path))
            page_text = clean_extracted_text(extract_text_from_image(image_path))
            if page_text:
                page_texts.append(f"[Page {page_index + 1}]\n{page_text}")

    return "\n\n".join(page_texts).strip()


def decode_upload_payload(file_name: str, content_base64: str) -> Path:
    ensure_uploads_dir()
    safe_name = "".join(char if char.isalnum() or char in "._-" else "_" for char in file_name).strip("._")
    safe_name = safe_name or f"upload_{current_timestamp()}"
    file_path = UPLOADS_DIR / f"{current_timestamp()}_{safe_name}"
    raw_bytes = base64.b64decode(content_base64.encode("utf-8"))
    file_path.write_bytes(raw_bytes)
    return file_path


def extract_uploaded_answer_text(file_path: Path) -> tuple[str, str]:
    suffix = file_path.suffix.lower()

    if suffix in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
        if not ocr_engine_available():
            raise RuntimeError("Tesseract OCR is not installed on this machine. Install Tesseract to evaluate handwritten image uploads.")
        text = extract_text_from_image(file_path)
        if not text:
            raise RuntimeError("OCR could not read any text from the uploaded image. Try a clearer image.")
        return text, "ocr-image"

    if suffix == ".pdf":
        if not ocr_engine_available():
            raise RuntimeError("Tesseract OCR is not installed on this machine. Install Tesseract to evaluate handwritten PDF uploads.")
        text = extract_text_from_pdf(file_path)
        if not text:
            raise RuntimeError("OCR could not read any text from the uploaded PDF. Try a clearer scan or convert the page to JPG/PNG.")
        return text, "ocr-pdf"

    raise RuntimeError("Unsupported file type. Upload JPG, JPEG, PNG, BMP, WEBP, or PDF.")


def concept_keywords(text: str) -> list[str]:
    stopwords = {
        "about", "after", "again", "also", "because", "before", "being", "between", "called",
        "clear", "concept", "could", "define", "during", "each", "exam", "example", "first",
        "from", "give", "good", "have", "helps", "important", "include", "into", "itself",
        "learn", "main", "many", "means", "model", "need", "only", "point", "related", "should",
        "show", "some", "step", "that", "their", "there", "these", "this", "through", "understand",
        "used", "using", "very", "what", "when", "where", "which", "with", "write",
    }
    cleaned = "".join(char.lower() if char.isalnum() else " " for char in text)
    seen = []
    for word in cleaned.split():
        if len(word) < 4 or word in stopwords or word.isdigit():
            continue
        if word not in seen:
            seen.append(word)
    return seen


def point_is_covered(answer_text: str, point_text: str) -> bool:
    normalized_answer = answer_text.lower()
    normalized_point = point_text.lower()
    if normalized_point and normalized_point in normalized_answer:
        return True

    point_keywords = concept_keywords(point_text)
    if not point_keywords:
        return False

    answer_keywords = set(concept_keywords(answer_text))
    matched = sum(1 for word in point_keywords if word in answer_keywords)
    required = 2 if len(point_keywords) >= 4 else 1
    return matched >= required


def topic_checklist(details: dict, topic: str) -> list[dict]:
    items = []
    if details.get("definition"):
        items.append({"label": "Definition", "text": details["definition"]})
    if details.get("formula"):
        items.append({"label": "Formula or rule", "text": details["formula"]})
    for point in details.get("flow", [])[:3]:
        items.append({"label": "Working point", "text": point})
    for point in details.get("algorithm", [])[:2]:
        items.append({"label": "Algorithm step", "text": point})
    for point in details.get("example", [])[:1]:
        items.append({"label": "Example", "text": point})
    for point in details.get("advantages", [])[:1]:
        items.append({"label": "Advantage", "text": point})
    if not items:
        items.append({"label": "Core idea", "text": f"Explain the meaning, working, and one example of {topic}."})
    return items


def build_model_answer(details: dict, topic: str) -> str:
    definition = details.get("definition", f"{topic} is an important machine learning topic.")
    flow = details.get("flow", [])[:3]
    algorithm = details.get("algorithm", [])[:3]
    example = details.get("example", [])[:1]
    formula = details.get("formula", "")

    parts = [definition]
    if formula:
        parts.append(f"Write the rule or formula as: {formula}.")
    if flow:
        parts.append("Then explain the working in steps: " + "; ".join(flow) + ".")
    if algorithm:
        parts.append("In exam language, mention the process clearly: " + "; ".join(algorithm) + ".")
    if example:
        parts.append("Support the answer with an example: " + example[0] + ".")
    return " ".join(part.strip() for part in parts if part).strip()


def normalize_string_list(value, fallback: list[str]) -> list[str]:
    if not isinstance(value, list):
        return fallback
    cleaned = [str(item).strip() for item in value if str(item).strip()]
    return cleaned or fallback


def normalize_evaluation_payload(parsed: dict, topic: str, level: str, details: dict, answer_text: str) -> dict:
    model_answer = str(parsed.get("modelAnswer", "")).strip() or build_model_answer(details, topic)
    score_value = parsed.get("score", 0)
    try:
        score = int(round(float(score_value)))
    except Exception:
        score = 0
    score = max(0, min(score, 10))

    return {
        "topic": str(parsed.get("topic", topic)).strip() or topic,
        "score": score,
        "maxScore": 10,
        "strengths": normalize_string_list(parsed.get("strengths"), ["Your answer attempts the topic."]),
        "mistakes": normalize_string_list(parsed.get("mistakes"), ["Add more accurate core points and structure."]),
        "missingPoints": normalize_string_list(parsed.get("missingPoints"), ["Include the definition, working steps, and one example."]),
        "whereWrong": normalize_string_list(parsed.get("whereWrong"), ["The answer needs more complete explanation of the core concept."]),
        "answerStructure": normalize_string_list(parsed.get("answerStructure"), ["Start with definition.", "Explain working steps.", "Add one example.", "End with application or conclusion."]),
        "matchedKeywords": concept_keywords(answer_text)[:12],
        "modelAnswer": model_answer,
        "level": level,
        "examinerNote": str(parsed.get("examinerNote", "")).strip() or "Write the answer in definition -> working -> example -> application order.",
    }


def fallback_evaluate_answer(question: str, answer: str, level: str, topic: str, details: dict) -> dict:
    answer_text = clean_extracted_text(answer.strip())
    normalized_answer = answer_text.lower()
    checklist = topic_checklist(details, topic)
    covered = [item for item in checklist if point_is_covered(answer_text, item["text"])]
    missing = [item for item in checklist if item not in covered]

    word_count = len(answer_text.split())
    coverage_ratio = (len(covered) / len(checklist)) if checklist else 0
    structure_score = 1 if any(term in normalized_answer for term in ["because", "therefore", "used", "works", "helps", "means"]) else 0
    example_score = 1 if details.get("example") and any(point_is_covered(answer_text, item) for item in details.get("example", [])[:1]) else 0
    length_score = 2 if word_count >= 120 else 1 if word_count >= 60 else 0
    score = round(min(10, (coverage_ratio * 7) + length_score + structure_score + example_score))

    strengths = []
    if covered:
        strengths.append(f"You covered {len(covered)} important exam points from this topic.")
    if word_count >= 60:
        strengths.append("Your answer has enough length to explain the concept in an exam setting.")
    if example_score:
        strengths.append("You included an example, which improves answer quality.")
    if not strengths:
        strengths.append("You identified the topic, but the answer needs more complete development.")

    missing_points = [f"{item['label']}: {item['text']}" for item in missing[:4]]

    mistakes = []
    if word_count < 40:
        mistakes.append("The answer is too short for a strong university-style response.")
    if missing:
        mistakes.append("Some key concepts are missing from the explanation.")
    if not example_score:
        mistakes.append("Add one clear example to show practical understanding.")
    if not structure_score:
        mistakes.append("Use clearer explanation words such as how it works, why it is used, and what result it gives.")
    if not mistakes:
        mistakes.append("The answer is good overall, but it can still be made sharper with more precise terminology.")

    where_wrong = []
    for item in missing[:3]:
        where_wrong.append(f"You did not clearly mention {item['label'].lower()}: {item['text']}")
    if word_count < 40:
        where_wrong.append("Your answer ends before developing the full explanation and exam wording.")
    if not where_wrong:
        where_wrong.append("Most of the important points are present, but the explanation can be made more exam-focused.")

    answer_structure = [
        f"Start with the definition of {topic}.",
        "Write 2 to 3 working points in order.",
        "Add one simple example or use case.",
        "End with one advantage, application, or short conclusion.",
    ]

    return {
        "topic": topic,
        "score": score,
        "maxScore": 10,
        "strengths": strengths,
        "mistakes": mistakes,
        "missingPoints": missing_points or ["Add the core concept, working steps, and one example."],
        "whereWrong": where_wrong,
        "answerStructure": answer_structure,
        "matchedKeywords": concept_keywords(answer_text)[:12],
        "modelAnswer": build_model_answer(details, topic),
        "level": level,
        "examinerNote": "Write in this order: definition -> working -> example -> application. That structure usually scores better in exams.",
    }


def ai_evaluate_answer(question: str, answer: str, level: str, topic: str, details: dict) -> dict | None:
    if not preferred_chat_provider():
        return None

    reference = {
        "definition": details.get("definition", ""),
        "formula": details.get("formula", ""),
        "flow": details.get("flow", [])[:4],
        "algorithm": details.get("algorithm", [])[:4],
        "example": details.get("example", [])[:2],
        "revision": details.get("revision", [])[:5],
        "examQuestions": details.get("examQuestions", [])[:3],
    }

    prompt = (
        "Evaluate this machine learning exam answer like a strict but helpful university teacher. "
        "Return strict JSON only with keys: "
        '{"topic":"...","score":0,"maxScore":10,"strengths":["..."],"mistakes":["..."],'
        '"missingPoints":["..."],"whereWrong":["..."],"answerStructure":["..."],'
        '"modelAnswer":"...","examinerNote":"..."}'
        "\n"
        f"Level: {level}\n"
        f"Question: {question}\n"
        f"Student answer: {answer}\n"
        f"Reference points: {json.dumps(reference)}\n"
        "Rules: score out of 10, be concrete, mention what is missing exactly, and write a model answer suitable for exams."
    )

    try:
        response_payload = make_openai_request({
            "model": resolved_chat_model(),
            "messages": [
                {"role": "system", "content": "You are an ML university examiner. Return valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        })
        answer_text = extract_ai_response_text(response_payload)
        parsed = extract_json_object_from_text(answer_text)
        if not isinstance(parsed, dict):
            return None
        return normalize_evaluation_payload(parsed, topic, level, details, answer)
    except Exception:
        return None


def evaluate_typed_answer(question: str, answer: str, level: str) -> dict:
    topic = student_topic_from_text(question)
    details = structured_topic_details(slugify_topic(topic), topic)
    ai_result = ai_evaluate_answer(question, answer, level, topic, details)
    if ai_result:
        return ai_result
    return fallback_evaluate_answer(question, answer, level, topic, details)


QUESTION_SECTION_PATTERN = re.compile(
    r"(?im)^\s*(?:q(?:uestion)?\s*)?((?:\d+[a-zA-Z]?|[a-zA-Z]))\s*[\)\].:-]?\s*(.*)$"
)
MARKS_PATTERN = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(?:marks?|mark|m)\b")
PAGE_MARKER_PATTERN = re.compile(r"(?im)^\s*\[page\s+\d+\]\s*$")


def normalize_section_label(label: str) -> str:
    cleaned = str(label).strip().lower()
    cleaned = cleaned.replace("question", "").replace("q", "")
    cleaned = "".join(char for char in cleaned if char.isalnum())
    return cleaned or "1"


def prepare_sheet_text(text: str) -> str:
    cleaned = clean_extracted_text(text)
    cleaned = PAGE_MARKER_PATTERN.sub("", cleaned)
    return clean_extracted_text(cleaned)


def parse_numbered_sections(text: str) -> list[dict]:
    prepared = prepare_sheet_text(text)
    matches = list(QUESTION_SECTION_PATTERN.finditer(prepared))
    if not matches:
        if prepared:
            return [{"number": "1", "title": prepared.splitlines()[0][:120], "text": prepared}]
        return []

    sections = []
    for index, match in enumerate(matches):
        section_start = match.end()
        section_end = matches[index + 1].start() if index + 1 < len(matches) else len(prepared)
        leading_text = match.group(2).strip()
        trailing_text = prepared[section_start:section_end].strip()
        full_text = "\n".join(part for part in [leading_text, trailing_text] if part).strip()
        sections.append({
            "number": normalize_section_label(match.group(1)),
            "title": leading_text[:120] if leading_text else f"Question {normalize_section_label(match.group(1)).upper()}",
            "text": full_text,
        })

    return sections


def paper_id() -> str:
    return f"paper-{current_timestamp()}-{random.randint(1000, 9999)}"


def question_summary_title(question_text: str) -> str:
    compact = " ".join((question_text or "").split())
    return compact[:120] or "Question"


def rubric_question_from_section(section: dict, level: str) -> dict:
    question_text = section.get("text", "").strip()
    topic = student_topic_from_text(question_text)
    details = structured_topic_details(slugify_topic(topic), topic)
    marks = marks_from_question_text(question_text)
    checklist = topic_checklist(details, topic)
    expected_points = [item["text"] for item in checklist[: min(5, max(3, int(round(marks))))]]
    keyword_seed = " ".join(expected_points + [question_text])

    return {
        "questionNumber": section["number"].upper(),
        "questionText": question_text,
        "questionTitle": section.get("title") or question_summary_title(question_text),
        "topic": topic,
        "marks": marks,
        "expectedPoints": expected_points or [f"Explain the core idea of {topic}.", "Add one example."],
        "modelAnswer": build_model_answer(details, topic),
        "keywords": concept_keywords(keyword_seed)[:18],
    }


def parse_question_paper_text(question_text: str, level: str) -> list[dict]:
    sections = parse_numbered_sections(question_text)
    return [rubric_question_from_section(section, level) for section in sections if section.get("text", "").strip()]


def normalize_rubric_questions(raw_questions, level: str) -> list[dict]:
    if not isinstance(raw_questions, list):
        return []

    normalized = []
    for index, raw in enumerate(raw_questions, start=1):
        question_number = str(raw.get("questionNumber", index)).strip().upper() or str(index)
        question_text = str(raw.get("questionText", "")).strip()
        question_title = str(raw.get("questionTitle", "")).strip() or question_summary_title(question_text)
        topic = student_topic_from_text(question_text or question_title)
        details = structured_topic_details(slugify_topic(topic), topic)
        try:
            marks = max(1.0, float(raw.get("marks", 10) or 10))
        except Exception:
            marks = 10.0

        expected_points = []
        if isinstance(raw.get("expectedPoints"), list):
            expected_points = [str(item).strip() for item in raw.get("expectedPoints", []) if str(item).strip()]
        if not expected_points:
            expected_points = [item["text"] for item in topic_checklist(details, topic)[:4]]

        model_answer = str(raw.get("modelAnswer", "")).strip() or build_model_answer(details, topic)
        keywords = raw.get("keywords", [])
        if isinstance(keywords, list):
            keywords = [str(item).strip() for item in keywords if str(item).strip()]
        else:
            keywords = []
        if not keywords:
            keywords = concept_keywords(" ".join(expected_points + [question_text]))[:18]

        normalized.append({
            "questionNumber": question_number,
            "questionText": question_text,
            "questionTitle": question_title,
            "topic": topic,
            "marks": marks,
            "expectedPoints": expected_points,
            "modelAnswer": model_answer,
            "keywords": keywords,
        })

    return normalized


def rubric_paper_summary(paper: dict) -> dict:
    questions = paper.get("questions", [])
    return {
        "paperId": paper.get("paperId", ""),
        "examTitle": paper.get("examTitle", "Untitled question paper"),
        "subject": paper.get("subject", "Machine Learning"),
        "level": paper.get("level", "UG"),
        "questionCount": len(questions),
        "totalMarks": round(sum(float(question.get("marks", 0) or 0) for question in questions), 2),
        "updatedAt": paper.get("updatedAt", 0),
    }


def load_rubric_papers(email: str) -> list[dict]:
    all_papers = load_list_store(RUBRIC_STORE_PATH)
    return [paper for paper in all_papers if str(paper.get("email", "")).strip().lower() == email.strip().lower()]


def find_rubric_paper(email: str, selected_paper_id: str) -> dict | None:
    for paper in load_rubric_papers(email):
        if str(paper.get("paperId", "")) == str(selected_paper_id):
            return paper
    return None


def rubric_sections_from_questions(questions: list[dict]) -> list[dict]:
    sections = []
    for question in questions:
        sections.append({
            "number": normalize_section_label(question.get("questionNumber", "")),
            "title": question.get("questionTitle", "") or question_summary_title(question.get("questionText", "")),
            "text": str(question.get("questionText", "")).strip(),
            "marks": float(question.get("marks", 10) or 10),
            "rubric": question,
        })
    return sections


def marks_from_question_text(question_text: str) -> float:
    match = MARKS_PATTERN.search(question_text or "")
    if not match:
        return 10.0
    try:
        return max(1.0, float(match.group(1)))
    except Exception:
        return 10.0


def grade_from_percentage(percent: float) -> str:
    if percent >= 90:
        return "A+"
    if percent >= 80:
        return "A"
    if percent >= 70:
        return "B+"
    if percent >= 60:
        return "B"
    if percent >= 50:
        return "C"
    if percent >= 40:
        return "D"
    return "F"


def build_unanswered_evaluation(question_text: str, level: str) -> dict:
    topic = student_topic_from_text(question_text)
    details = structured_topic_details(slugify_topic(topic), topic)
    checklist = topic_checklist(details, topic)[:4]
    return {
        "topic": topic,
        "score": 0,
        "maxScore": 10,
        "strengths": ["No answer text was matched for this question."],
        "mistakes": ["The system could not find a corresponding answer for this question number in the uploaded copy."],
        "missingPoints": [f"{item['label']}: {item['text']}" for item in checklist] or ["Write the definition, working, and one example."],
        "whereWrong": ["Answer not found under the same question number in the uploaded answer sheet."],
        "answerStructure": [
            "Start with the direct definition.",
            "Write 2 to 3 core working points.",
            "Add one example or use case.",
            "End with one application or conclusion.",
        ],
        "matchedKeywords": [],
        "modelAnswer": build_model_answer(details, topic),
        "level": level,
        "examinerNote": "Make sure the answer sheet clearly shows the same question number as the question paper.",
    }


def extract_uploaded_text(file_name: str, content_base64: str, required_kind: str) -> tuple[str, str]:
    file_path = decode_upload_payload(file_name, content_base64)
    extracted_text, source = extract_uploaded_answer_text(file_path)
    if extracted_text_score(extracted_text) < 20 and len(prepare_sheet_text(extracted_text).split()) < 5:
        raise RuntimeError(
            f"OCR could not confidently read the uploaded {required_kind}. Upload a clearer image/PDF scan or crop only the relevant page."
        )
    return extracted_text, source


def evaluate_answer_against_rubric(question_record: dict, answer_text: str, level: str) -> dict:
    topic = str(question_record.get("topic", "")).strip() or student_topic_from_text(question_record.get("questionText", ""))
    details = structured_topic_details(slugify_topic(topic), topic)
    expected_points = [str(item).strip() for item in question_record.get("expectedPoints", []) if str(item).strip()]
    if not expected_points:
        expected_points = [item["text"] for item in topic_checklist(details, topic)[:4]]

    cleaned_answer = clean_extracted_text(answer_text)
    covered = [point for point in expected_points if point_is_covered(cleaned_answer, point)]
    missing = [point for point in expected_points if point not in covered]
    word_count = len(cleaned_answer.split())
    score_ratio = (len(covered) / len(expected_points)) if expected_points else 0
    score = round(min(10, (score_ratio * 8) + (2 if word_count >= 80 else 1 if word_count >= 40 else 0)))

    strengths = []
    if covered:
        strengths.append(f"You covered {len(covered)} expected rubric points.")
    if word_count >= 40:
        strengths.append("The answer has enough length to express the concept.")
    if not strengths:
        strengths.append("The answer attempts the topic but needs more rubric points.")

    mistakes = []
    if missing:
        mistakes.append("Some expected rubric points are missing.")
    if word_count < 30:
        mistakes.append("The answer is too short for full marks.")
    if not mistakes:
        mistakes.append("The answer is good overall but can still be sharper in wording and completeness.")

    return {
        "topic": topic,
        "score": score,
        "maxScore": 10,
        "strengths": strengths,
        "mistakes": mistakes,
        "missingPoints": missing[:5] or ["Add clearer explanation for the expected points."],
        "whereWrong": [f"Missing expected point: {point}" for point in missing[:4]] or ["Most rubric points are present."],
        "answerStructure": [
            "Start with a direct definition.",
            "Cover the expected key points one by one.",
            "Add one suitable example if relevant.",
            "End with a short concluding line or application.",
        ],
        "matchedKeywords": concept_keywords(cleaned_answer)[:12],
        "modelAnswer": str(question_record.get("modelAnswer", "")).strip() or build_model_answer(details, topic),
        "level": level,
        "examinerNote": "This score is based on rubric coverage of the expected answer points.",
    }


def evaluate_answer_sheet(question_text: str, answer_text: str, level: str, rubric_questions: list[dict] | None = None) -> dict:
    question_sections = rubric_sections_from_questions(rubric_questions) if rubric_questions else parse_numbered_sections(question_text)
    answer_sections = parse_numbered_sections(answer_text)
    answer_map = {section["number"]: section for section in answer_sections}

    if not question_sections:
        raise RuntimeError("No numbered questions could be found. Type or upload the question paper using clear numbering like 1., 2., Q3.")

    if not answer_sections and prepare_sheet_text(answer_text):
        answer_sections = [{"number": question_sections[0]["number"], "title": "Answer", "text": prepare_sheet_text(answer_text)}]
        answer_map = {answer_sections[0]["number"]: answer_sections[0]}

    per_question = []
    total_marks = 0.0
    awarded_marks = 0.0
    matched_count = 0

    for section in question_sections:
        question_number = section["number"]
        marks = float(section.get("marks", 0) or 0) or marks_from_question_text(section["text"])
        total_marks += marks
        answer_section = answer_map.get(question_number)
        answer_body = answer_section["text"] if answer_section else ""
        rubric_record = section.get("rubric")

        if answer_body.strip():
            evaluation = evaluate_answer_against_rubric(rubric_record, answer_body, level) if rubric_record else evaluate_typed_answer(section["text"], answer_body, level)
            matched_count += 1
        else:
            evaluation = build_unanswered_evaluation(section["text"], level)

        scaled_marks = round((evaluation["score"] / max(evaluation["maxScore"], 1)) * marks, 2)
        awarded_marks += scaled_marks
        percent = (scaled_marks / marks) * 100 if marks else 0

        per_question.append({
            "questionNumber": question_number.upper(),
            "questionText": section["text"],
            "questionTitle": section["title"],
            "maxMarks": marks,
            "awardedMarks": scaled_marks,
            "grade": grade_from_percentage(percent),
            "matchedAnswerText": answer_body,
            "evaluation": evaluation,
        })

    overall_percent = round((awarded_marks / total_marks) * 100, 1) if total_marks else 0.0
    return {
        "questionCount": len(question_sections),
        "matchedAnswerCount": matched_count,
        "totalMarks": round(total_marks, 2),
        "awardedMarks": round(awarded_marks, 2),
        "percentage": overall_percent,
        "grade": grade_from_percentage(overall_percent),
        "perQuestion": per_question,
    }


def progress_payload(email: str, level: str = "") -> dict:
    practice_items = [item for item in load_list_store(PRACTICE_STORE_PATH) if item.get("email") == email]
    exam_items = [item for item in load_list_store(EXAM_STORE_PATH) if item.get("email") == email]
    if level:
        practice_items = [item for item in practice_items if item.get("level") == level]
        exam_items = [item for item in exam_items if item.get("level") == level]

    practice_attempts = len(practice_items)
    exam_attempts = len(exam_items)
    total_scored = sum(item.get("score", 0) for item in practice_items + exam_items)
    total_possible = sum(item.get("total", 0) for item in practice_items) + sum(item.get("maxScore", 0) for item in exam_items)
    readiness = round((total_scored / total_possible) * 100) if total_possible else 0

    topic_scores = {}
    for item in practice_items:
        topic = item.get("topic", "Machine Learning")
        entry = topic_scores.setdefault(topic, {"score": 0, "total": 0})
        entry["score"] += item.get("score", 0)
        entry["total"] += item.get("total", 0)
    for item in exam_items:
        topic = item.get("topic", "Machine Learning")
        entry = topic_scores.setdefault(topic, {"score": 0, "total": 0})
        entry["score"] += item.get("score", 0)
        entry["total"] += item.get("maxScore", 0)

    ranked_topics = []
    for topic, values in topic_scores.items():
        total = values["total"] or 1
        ranked_topics.append((topic, round((values["score"] / total) * 100)))
    ranked_topics.sort(key=lambda item: item[1], reverse=True)

    strong_topics = [topic for topic, _ in ranked_topics[:3]] or ["Start practice to identify strong topics."]
    weak_topics = [topic for topic, _ in ranked_topics[-3:] if topic not in strong_topics] or ["Take one practice test to reveal revision areas."]

    summary = (
        "Your practice consistency is improving."
        if readiness >= 70 else
        "You are building a foundation, but more revision is needed."
        if readiness >= 40 else
        "Start with one topic, one practice set, and one typed answer to build momentum."
    )

    next_step = (
        f"Revise {weak_topics[0]}, then attempt one MCQ set and one subjective answer."
        if weak_topics and "Start practice" not in weak_topics[0] and "Take one practice" not in weak_topics[0]
        else "Generate a practice set, submit it, and revisit the weakest topic."
    )

    return {
        "email": email,
        "level": level or "All",
        "readiness": readiness,
        "summary": summary,
        "practiceAttempts": practice_attempts,
        "examAttempts": exam_attempts,
        "strongTopics": strong_topics,
        "weakTopics": weak_topics,
        "nextStep": next_step,
    }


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


def twilio_settings() -> dict:
    return {
        "account_sid": get_secret("TWILIO_ACCOUNT_SID"),
        "auth_token": get_secret("TWILIO_AUTH_TOKEN"),
        "verify_service_sid": get_secret("TWILIO_VERIFY_SERVICE_SID"),
    }


def can_send_sms() -> bool:
    settings = twilio_settings()
    return all([
        settings["account_sid"],
        settings["auth_token"],
        settings["verify_service_sid"],
    ])


def twilio_verify_request(path: str, form_data: dict) -> dict:
    settings = twilio_settings()
    credentials = f"{settings['account_sid']}:{settings['auth_token']}".encode("utf-8")
    auth_header = "Basic " + base64.b64encode(credentials).decode("ascii")
    request = Request(
        url=f"https://verify.twilio.com/v2/Services/{settings['verify_service_sid']}/{path}",
        data=urlencode(form_data).encode("utf-8"),
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urlopen(request, context=ssl.create_default_context(), timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Twilio Verify error {exc.code}: {error_body}") from exc


def send_phone_otp_via_twilio(phone: str) -> dict:
    return twilio_verify_request(
        "Verifications",
        {
            "To": f"+{phone}" if not phone.startswith("+") else phone,
            "Channel": "sms",
        },
    )


def verify_phone_otp_via_twilio(phone: str, otp: str) -> dict:
    return twilio_verify_request(
        "VerificationCheck",
        {
            "To": f"+{phone}" if not phone.startswith("+") else phone,
            "Code": otp,
        },
    )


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


def extract_gemini_text(response_payload: dict) -> str:
    candidates = response_payload.get("candidates", [])
    if not candidates:
        return ""

    content = candidates[0].get("content", {})
    parts = content.get("parts", [])
    collected = []
    for part in parts:
        if isinstance(part, dict) and part.get("text"):
            collected.append(part["text"])
    return "\n".join(collected).strip()


def extract_ai_response_text(response_payload: dict, provider_override: str | None = None) -> str:
    provider = provider_override or preferred_chat_provider()
    if provider == "gemini":
        return extract_gemini_text(response_payload)
    return extract_chat_completions_text(response_payload)


def mime_type_for_file(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".bmp": "image/bmp",
        ".webp": "image/webp",
    }
    return mime_map.get(suffix, "application/octet-stream")


def gemini_vision_available() -> bool:
    return bool(get_secret("GEMINI_API_KEY"))


def gemini_inline_request(parts: list[dict], response_mime_type: str = "text/plain") -> dict:
    api_key = get_secret("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    request_url = GEMINI_GENERATE_CONTENT_URL.format(model=resolved_chat_model("gemini"), api_key=api_key)
    payload = {
        "contents": [
            {
                "parts": parts,
            }
        ],
        "generationConfig": {
            "responseMimeType": response_mime_type,
        },
    }
    request = Request(
        request_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, context=ssl.create_default_context(), timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def gemini_transcribe_image(file_path: Path, prompt: str) -> str:
    if not gemini_vision_available():
        return ""

    image_bytes = file_path.read_bytes()
    if len(image_bytes) > 18 * 1024 * 1024:
        return ""

    response_payload = gemini_inline_request(
        [
            {"text": prompt},
            {
                "inline_data": {
                    "mime_type": mime_type_for_file(file_path),
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            },
        ],
        response_mime_type="text/plain",
    )
    return clean_extracted_text(extract_gemini_text(response_payload))


def gemini_transcribe_pdf(file_path: Path, prompt: str) -> str:
    if not gemini_vision_available():
        return ""

    pdf_bytes = file_path.read_bytes()
    if len(pdf_bytes) > 45 * 1024 * 1024:
        return ""

    response_payload = gemini_inline_request(
        [
            {
                "inline_data": {
                    "mime_type": "application/pdf",
                    "data": base64.b64encode(pdf_bytes).decode("ascii"),
                }
            },
            {"text": prompt},
        ],
        response_mime_type="text/plain",
    )
    return clean_extracted_text(extract_gemini_text(response_payload))


def extract_json_object_from_text(text: str) -> dict:
    candidate = (text or "").strip()
    if not candidate:
        raise RuntimeError("AI returned empty output.")

    if candidate.startswith("```"):
        lines = candidate.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        candidate = "\n".join(lines).strip()

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    start = candidate.find("{")
    end = candidate.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(candidate[start:end + 1])
        except json.JSONDecodeError:
            pass

    raise RuntimeError("AI returned invalid JSON.")


def configured_chat_providers() -> list[str]:
    providers = []
    if get_secret("GEMINI_API_KEY"):
        providers.append("gemini")
    if get_secret("DEEPSEEK_API_KEY"):
        providers.append("deepseek")
    if get_secret("HUGGINGFACE_API_KEY"):
        providers.append("huggingface")
    if get_secret("OPENAI_API_KEY"):
        providers.append("openai")
    return providers


def preferred_chat_provider() -> str:
    providers = configured_chat_providers()
    return providers[0] if providers else ""


def resolved_chat_model(provider_override: str | None = None) -> str:
    provider = provider_override or preferred_chat_provider()
    configured = get_secret("EDU_AI_CHAT_MODEL", "").strip()

    if provider == "gemini":
        if configured and configured.lower().startswith("gemini"):
            return configured
        return get_secret("GEMINI_CHAT_MODEL", "gemini-2.5-flash")

    if provider == "deepseek":
        if configured and not configured.lower().startswith("gpt-") and not configured.lower().startswith("qwen/"):
            return configured
        return get_secret("DEEPSEEK_CHAT_MODEL", "deepseek-v4-flash")

    if provider == "huggingface":
        if configured and not configured.lower().startswith("gpt-"):
            return configured
        return get_secret("HUGGINGFACE_CHAT_MODEL", "meta-llama/Llama-3.1-8B-Instruct:hf-inference")

    return configured or "gpt-4.1-mini"


def provider_model_candidates(provider: str) -> list[str]:
    candidates = []

    def add(model_name: str) -> None:
        cleaned = str(model_name or "").strip()
        if cleaned and cleaned not in candidates:
            candidates.append(cleaned)

    add(resolved_chat_model(provider))

    if provider == "gemini":
        add(get_secret("GEMINI_CHAT_MODEL", ""))
        add("gemini-2.5-flash-lite")
        add("gemini-2.5-flash")
    elif provider == "deepseek":
        add(get_secret("DEEPSEEK_CHAT_MODEL", ""))
        add("deepseek-v4-flash")
    elif provider == "huggingface":
        add(get_secret("HUGGINGFACE_CHAT_MODEL", ""))
        add("meta-llama/Llama-3.1-8B-Instruct:hf-inference")
    else:
        add(get_secret("OPENAI_CHAT_MODEL", ""))
        add("gpt-4.1-mini")

    return candidates


def make_openai_request(payload: dict, provider_override: str | None = None) -> dict:
    provider = provider_override or preferred_chat_provider()
    if not provider:
        raise RuntimeError("No AI API key is configured on the server.")

    api_key = (
        get_secret("GEMINI_API_KEY")
        if provider == "gemini"
        else
        get_secret("DEEPSEEK_API_KEY")
        if provider == "deepseek"
        else get_secret("HUGGINGFACE_API_KEY")
        if provider == "huggingface"
        else get_secret("OPENAI_API_KEY")
    )

    if provider == "gemini":
        request_url = GEMINI_GENERATE_CONTENT_URL.format(model=payload.get("model") or resolved_chat_model(provider), api_key=api_key)
        provider_name = "Gemini"
        gemini_contents = []
        wants_json = isinstance(payload.get("response_format"), dict) and payload.get("response_format", {}).get("type") == "json_object"
        for message in payload.get("messages", []):
            role = "model" if message.get("role") == "assistant" else "user"
            text = str(message.get("content", "")).strip()
            if not text:
                continue
            gemini_contents.append({
                "role": role,
                "parts": [{"text": text}],
            })
        payload = {
            "contents": gemini_contents
        }
        if wants_json:
            payload["generationConfig"] = {"responseMimeType": "application/json"}
    else:
        request_url = (
            DEEPSEEK_CHAT_COMPLETIONS_URL
            if provider == "deepseek"
            else HUGGINGFACE_CHAT_COMPLETIONS_URL
            if provider == "huggingface"
            else OPENAI_CHAT_COMPLETIONS_URL
        )
        provider_name = "DeepSeek" if provider == "deepseek" else "Hugging Face" if provider == "huggingface" else "OpenAI"

    if provider == "huggingface":
        payload = {**payload, "model": payload.get("model") or resolved_chat_model(provider)}
    elif provider == "deepseek":
        payload = {**payload, "model": payload.get("model") or resolved_chat_model(provider)}

    request = Request(
        request_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=(
            {
                "Content-Type": "application/json",
            }
            if provider == "gemini"
            else {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            }
        ),
        method="POST",
    )

    try:
        with urlopen(request, context=ssl.create_default_context(), timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{provider_name} API error {exc.code}: {error_body}") from exc


def is_quota_error(error: Exception) -> bool:
    message = str(error).lower()
    return "insufficient_quota" in message or "exceeded your current quota" in message


def is_transient_ai_error(error: Exception) -> bool:
    message = str(error).lower()
    transient_signals = [
        "503",
        "unavailable",
        "high demand",
        "try again later",
        "temporarily",
        "overloaded",
        "deadline exceeded",
        "timed out",
        "timeout",
        "connection reset",
    ]
    return any(signal in message for signal in transient_signals)


def comparison_topic_from_text(text: str, primary_topic: str) -> str:
    lowered = text.lower()
    known_topics = sorted(all_syllabus_topics().values(), key=len, reverse=True)
    for title in known_topics:
        if title.lower() in lowered and title.lower() != primary_topic.lower():
            return title
    return ""


def bullet_lines(items: list[str], limit: int = 4) -> list[str]:
    return [f"- {item}" for item in items[:limit] if item]


def fallback_chat_response(messages: list, student_level: str | None) -> str:
    user_messages = [
        str(message.get("content", "")).strip()
        for message in messages
        if message.get("role") == "user" and str(message.get("content", "")).strip()
    ]
    latest_question = user_messages[-1] if user_messages else "Explain machine learning."
    lower_question = latest_question.lower()
    topic = student_topic_from_text(latest_question)
    details = structured_topic_details(slugify_topic(topic), topic)
    learner_level = student_level or "student"

    intro = f"Built-in tutor mode is active for {learner_level} level because the live AI service is not available right now."

    if any(word in lower_question for word in ["difference", "compare", "vs", "versus"]):
        other_topic = comparison_topic_from_text(latest_question, topic)
        if other_topic:
            other_details = structured_topic_details(slugify_topic(other_topic), other_topic)
            return "\n".join([
                intro,
                "",
                f"{topic} vs {other_topic}",
                "",
                f"- {topic}: {details.get('definition', '')}",
                f"- {other_topic}: {other_details.get('definition', '')}",
                "",
                "Key difference:",
                f"- {topic}: {details.get('advantages', [''])[0] or 'Use it based on the problem type.'}",
                f"- {other_topic}: {other_details.get('advantages', [''])[0] or 'Use it based on the problem type.'}",
                "",
                "How to remember it:",
                f"- Think of {topic} through {details.get('flow', ['core steps'])[0]}.",
                f"- Think of {other_topic} through {other_details.get('flow', ['core steps'])[0]}.",
            ])

    if any(word in lower_question for word in ["formula", "equation", "mathematical", "math"]):
        return "\n".join([
            intro,
            "",
            f"Topic: {topic}",
            "",
            f"Formula or core rule: {details.get('formula', 'No single formula is needed for this topic.')}",
            "",
            "Meaning:",
            f"- {details.get('definition', '')}",
            "",
            "Remember this with:",
            *bullet_lines(details.get("flow", []), 3),
        ])

    if any(word in lower_question for word in ["code", "python", "program", "implementation"]):
        return "\n".join([
            intro,
            "",
            f"Topic: {topic}",
            "",
            "Short explanation:",
            f"- {details.get('definition', '')}",
            "",
            "Code example:",
            "```python",
            details.get("codeExample", f"print('{topic}')"),
            "```",
            "",
            "Use this after understanding the concept and one example.",
        ])

    if any(word in lower_question for word in ["exam", "revision", "important points", "short note", "note", "summary"]):
        revision_points = details.get("revision", []) or details.get("flow", [])
        exam_questions = details.get("examQuestions", [])
        return "\n".join([
            intro,
            "",
            f"Revision notes on {topic}",
            "",
            *bullet_lines(revision_points, 5),
            "",
            "Practice questions:",
            *bullet_lines(exam_questions, 3),
        ])

    if any(word in lower_question for word in ["study plan", "how to study", "plan", "roadmap"]):
        return "\n".join([
            intro,
            "",
            f"Quick study plan for {topic}",
            "",
            "Step 1:",
            f"- Read the definition: {details.get('definition', '')}",
            "Step 2:",
            *bullet_lines(details.get("flow", []), 2),
            "Step 3:",
            *bullet_lines(details.get("example", []), 1),
            "Step 4:",
            *bullet_lines(details.get("examQuestions", []), 2),
        ])

    if any(word in lower_question for word in ["advantage", "benefit", "pros", "limitation", "cons", "disadvantage"]):
        return "\n".join([
            intro,
            "",
            f"Topic: {topic}",
            "",
            "Advantages:",
            *bullet_lines(details.get("advantages", []), 3),
            "",
            "Limitations:",
            *bullet_lines(details.get("limitations", []), 3),
        ])

    if any(word in lower_question for word in ["example", "real world", "use case", "application"]):
        return "\n".join([
            intro,
            "",
            f"Topic: {topic}",
            "",
            "Simple explanation:",
            f"- {details.get('definition', '')}",
            "",
            "Examples:",
            *bullet_lines(details.get("example", []), 3),
        ])

    if any(word in lower_question for word in ["what is", "define", "meaning", "explain"]):
        return "\n".join([
            intro,
            "",
            f"Topic: {topic}",
            "",
            f"Definition: {details.get('definition', topic + ' is an important machine learning topic.')}",
            "",
            "How it works:",
            *bullet_lines(details.get("flow", []), 4),
            "",
            "One example:",
            *bullet_lines(details.get("example", []), 1),
        ])

    return "\n".join([
        intro,
        "",
        f"I understood your question as related to {topic}.",
        "",
        f"Core idea: {details.get('definition', '')}",
        "",
        "Useful points:",
        *bullet_lines(details.get("flow", []), 3),
        *bullet_lines(details.get("advantages", []), 2),
        "",
        "If you want, ask again in one of these forms:",
        f"- define {topic}",
        f"- compare {topic} with another topic",
        f"- give exam points on {topic}",
        f"- show code for {topic}",
    ])


def generate_chat_response(messages: list, student_level: str | None) -> str:
    provider = preferred_chat_provider()
    deduped_models = provider_model_candidates(provider)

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
        "model": deduped_models[0],
        "messages": chat_messages,
    }

    last_error = None
    for index, candidate_model in enumerate(deduped_models):
        payload["model"] = candidate_model
        try:
            response_payload = make_openai_request(payload, provider_override=provider)
            answer = extract_ai_response_text(response_payload, provider_override=provider)
            if answer:
                return answer
        except RuntimeError as exc:
            last_error = exc
            if is_quota_error(exc):
                return fallback_chat_response(messages, student_level)
            if is_transient_ai_error(exc) and index < len(deduped_models) - 1:
                continue
            if is_transient_ai_error(exc):
                return fallback_chat_response(messages, student_level)
            if index < len(deduped_models) - 1:
                continue
            raise exc

    if last_error and is_transient_ai_error(last_error):
        return fallback_chat_response(messages, student_level)
    return fallback_chat_response(messages, student_level)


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
                "explanation": f"The correct answer is the definition because it directly states what {topic} means.",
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
                "explanation": f"This option is correct because it states a valid use or strength of {topic}.",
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
                "explanation": f"This is correct because understanding the first workflow step helps build the full concept of {topic}.",
            },
        ]

    questions = []
    for index in range(count):
        template = bank[index % len(bank)]
        questions.append({
            "question": template["question"],
            "options": template["options"][:],
            "answer": template["answer"],
            "explanation": template.get("explanation") or f"The correct answer is {template['answer']} because it best matches the concept of {topic}.",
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


def normalize_generated_questions(parsed: dict, payload: dict) -> dict:
    requested_type = str(payload.get("questionType", "objective")).strip() or "objective"
    topic = str(payload.get("topic", "Machine Learning")).strip() or "Machine Learning"
    level = str(payload.get("level", "UG")).strip() or "UG"
    difficulty = str(payload.get("difficulty", "Easy")).strip() or "Easy"
    count = max(1, min(int(payload.get("count", 5) or 5), 10))

    if requested_type == "subjective":
        fallback_bank = fallback_subjective_questions(topic, level, difficulty, count)
        normalized = []
        for index, item in enumerate(parsed.get("questions", [])):
            question = str(item.get("question", "")).strip()
            answer_guide = str(item.get("answerGuide", "")).strip()
            if not question:
                continue
            normalized.append({
                "question": question,
                "answerGuide": answer_guide or fallback_bank[index % len(fallback_bank)]["answerGuide"],
            })
        while len(normalized) < count:
            normalized.append(fallback_bank[len(normalized) % len(fallback_bank)])
        return {
            "questionType": "subjective",
            "questions": normalized[:count],
        }

    fallback_bank = fallback_objective_questions(topic, level, count)
    normalized = []
    for index, item in enumerate(parsed.get("questions", [])):
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        raw_options = item.get("options", [])
        options = []
        if isinstance(raw_options, list):
            for raw_option in raw_options:
                value = str(raw_option).strip()
                if value and value not in options:
                    options.append(value)

        fallback_item = fallback_bank[index % len(fallback_bank)]
        if answer and answer not in options:
            options.append(answer)
        for fallback_option in fallback_item["options"]:
            if len(options) >= 4:
                break
            if fallback_option not in options:
                options.append(fallback_option)

        if not question or len(options) < 4:
            normalized.append(fallback_item)
            continue

        options = options[:4]
        if answer not in options:
            answer = fallback_item["answer"] if fallback_item["answer"] in options else options[0]

        normalized.append({
            "question": question,
            "options": options,
            "answer": answer,
            "explanation": explanation or fallback_item.get("explanation") or f"The correct answer is {answer} because it best fits the concept being tested.",
        })

    while len(normalized) < count:
        normalized.append(fallback_bank[len(normalized) % len(fallback_bank)])

    return {
        "questionType": "objective",
        "questions": normalized[:count],
    }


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
    providers = configured_chat_providers()
    if not providers:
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
            f"Generate {count} university-style subjective {subject} questions for topic {topic}. "
            f"Level: {level}. Difficulty: {difficulty}. Focus: {focus}. "
            "Make them sound like real exam or model-paper questions. "
            "Return strict JSON only in this shape: "
            + schema_hint
        )
    else:
        schema_hint = (
            '{"questionType":"objective","questions":[{"question":"...","options":["...","...","...","..."],"answer":"...","explanation":"..."}]}'
        )
        prompt = (
            f"Generate {count} university-style objective {subject} questions for topic {topic}. "
            f"Level: {level}. Difficulty: {difficulty}. Goal: {goal}. "
            "Each question must have exactly 4 realistic options, one correct answer, and a one-line explanation. "
            "The questions should look like proper exam practice questions, not broken definitions or placeholders. "
            "Return strict JSON only in this shape: "
            + schema_hint
        )

    last_error = None
    primary_provider = providers[0]

    for provider in providers:
        for candidate_model in provider_model_candidates(provider):
            try:
                response_payload = make_openai_request({
                    "model": candidate_model,
                    "messages": [
                        {"role": "system", "content": "You generate clean educational question sets and return valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    "response_format": {"type": "json_object"},
                }, provider_override=provider)
                answer = extract_ai_response_text(response_payload, provider_override=provider)
                if not answer.strip():
                    raise RuntimeError("Question generator returned empty output.")
                parsed = extract_json_object_from_text(answer)
                if not isinstance(parsed, dict) or "questions" not in parsed:
                    raise RuntimeError("Question generator returned unexpected data.")
                normalized = normalize_generated_questions(parsed, payload)
                normalized["generator"] = provider or "ai"
                if provider != primary_provider:
                    normalized["notice"] = f"Primary AI was unavailable, so a backup {provider.title()} generator was used."
                return normalized
            except Exception as exc:
                last_error = exc
                continue

    fallback = fallback_questions(payload)
    if last_error:
        error_message = str(last_error).lower()
        if is_quota_error(last_error):
            fallback["notice"] = "AI quota reached. Showing built-in questions."
        elif "empty output" in error_message or "invalid json" in error_message or "unexpected data" in error_message:
            fallback["notice"] = "Live AI returned incomplete question data, so built-in exam-style questions are shown instead."
        else:
            fallback["notice"] = "Live generator had trouble, so built-in exam-style questions are shown instead."
    return fallback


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

        if parsed.path == "/api/progress":
            self.handle_progress(parsed.query)
            return

        if parsed.path == "/api/question-paper":
            self.handle_question_paper(parsed.query)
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

        if parsed.path == "/api/save-question-paper":
            self.handle_save_question_paper()
            return

        if parsed.path == "/api/reset-syllabus":
            self.handle_reset_syllabus()
            return

        if parsed.path == "/api/feedback":
            self.handle_submit_feedback()
            return

        if parsed.path == "/api/evaluate-typed-answer":
            self.handle_evaluate_typed_answer()
            return

        if parsed.path == "/api/evaluate-upload-answer":
            self.handle_evaluate_upload_answer()
            return

        if parsed.path == "/api/evaluate-answer-sheet":
            self.handle_evaluate_answer_sheet()
            return

        if parsed.path == "/api/save-practice-result":
            self.handle_save_practice_result()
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

        phone = normalize_phone(str(payload.get("phone", "")).strip())
        email = str(payload.get("email", "")).strip().lower()
        identifier = phone or email

        if phone and len(phone) < 10:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter a valid phone number."})
            return

        if not identifier or (not phone and "@" not in email):
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter a valid phone number or email address."})
            return

        otp = f"{random.randint(0, 999999):06d}"
        OTP_STORE[identifier] = {
            "otp": otp,
            "expires_at": time.time() + OTP_TTL_SECONDS,
        }

        if phone and can_send_sms():
            try:
                send_phone_otp_via_twilio(phone)
            except Exception as exc:
                json_response(
                    self,
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "ok": False,
                        "message": "Failed to send OTP SMS. Check Twilio settings.",
                        "details": str(exc),
                    },
                )
                return

            json_response(
                self,
                HTTPStatus.OK,
                {
                    "ok": True,
                    "message": "OTP sent to your phone number.",
                    "delivery": "sms",
                },
            )
            return

        if email and can_send_email():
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
                "message": "Real OTP delivery is not configured yet. OTP generated in development mode.",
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
        phone = normalize_phone(str(payload.get("phone", "")).strip())
        level = str(payload.get("level", "")).strip()
        otp = str(payload.get("otp", "")).strip()

        if not name:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter your full name."})
            return

        if phone and len(phone) < 10:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter a valid phone number."})
            return

        identifier = phone or email
        if not identifier or (not phone and "@" not in email):
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter a valid phone number or email address."})
            return

        if level not in {"UG", "PG", "BTech", "MTech"}:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Select a valid academic level."})
            return

        if phone and can_send_sms():
            try:
                verification_result = verify_phone_otp_via_twilio(phone, otp)
            except Exception as exc:
                json_response(
                    self,
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "ok": False,
                        "message": "Failed to verify OTP SMS. Check Twilio settings.",
                        "details": str(exc),
                    },
                )
                return

            if str(verification_result.get("status", "")).lower() != "approved":
                json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Incorrect OTP."})
                return
        else:
            otp_entry = OTP_STORE.get(identifier)
            if not otp_entry:
                json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Send OTP first or request a new OTP."})
                return

            if otp_entry["otp"] != otp:
                json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Incorrect OTP."})
                return

            OTP_STORE.pop(identifier, None)

        student_email = email or synthetic_email_from_phone(phone)
        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Login verified successfully.",
                "student": {
                    "name": name,
                    "email": student_email,
                    "phone": phone,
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
            if is_quota_error(exc) or is_transient_ai_error(exc):
                json_response(
                    self,
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "answer": fallback_chat_response(messages, student_level),
                        "notice": "Live AI is busy right now. Built-in tutor mode is active.",
                    },
                )
                return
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
        gemini_key = get_secret("GEMINI_API_KEY")
        deepseek_key = get_secret("DEEPSEEK_API_KEY")
        huggingface_key = get_secret("HUGGINGFACE_API_KEY")
        chat_model = resolved_chat_model()
        smtp_ready = can_send_email()
        provider = preferred_chat_provider()

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "openaiConfigured": bool(api_key or huggingface_key or deepseek_key or gemini_key),
                "aiProvider": provider or "none",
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
        level = str(params.get("level", [""])[0]).strip()

        topic = topic_payload(slug, level)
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

    def handle_progress(self, query: str) -> None:
        params = parse_qs(query)
        email = str(params.get("email", [""])[0]).strip().lower()
        level = str(params.get("level", [""])[0]).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Valid email is required."})
            return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "progress": progress_payload(email, level),
            },
        )

    def handle_question_paper(self, query: str) -> None:
        params = parse_qs(query)
        email = str(params.get("email", [""])[0]).strip().lower()
        selected_paper_id = str(params.get("paperId", [""])[0]).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Valid email is required."})
            return

        papers = load_rubric_papers(email)
        papers.sort(key=lambda item: int(item.get("updatedAt", 0) or 0), reverse=True)

        selected_paper = None
        if selected_paper_id:
            selected_paper = find_rubric_paper(email, selected_paper_id)
            if not selected_paper:
                json_response(self, HTTPStatus.NOT_FOUND, {"ok": False, "message": "Question paper not found."})
                return

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "papers": [rubric_paper_summary(paper) for paper in papers],
                "paper": selected_paper,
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
        twilio_account_sid = str(payload.get("TWILIO_ACCOUNT_SID", "")).strip()
        twilio_auth_token = str(payload.get("TWILIO_AUTH_TOKEN", "")).strip()
        twilio_verify_service_sid = str(payload.get("TWILIO_VERIFY_SERVICE_SID", "")).strip()

        if not api_key and not (smtp_username and smtp_password) and not (twilio_account_sid and twilio_auth_token and twilio_verify_service_sid):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {
                    "ok": False,
                    "message": "Add an AI API key, sender email SMTP details, or Twilio SMS details before saving setup.",
                },
            )
            return

        config = load_local_config()
        if api_key:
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
        if twilio_account_sid:
            config["TWILIO_ACCOUNT_SID"] = twilio_account_sid
        if twilio_auth_token:
            config["TWILIO_AUTH_TOKEN"] = twilio_auth_token
        if twilio_verify_service_sid:
            config["TWILIO_VERIFY_SERVICE_SID"] = twilio_verify_service_sid

        save_local_config(config)
        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Local server configuration saved.",
            },
        )

    def handle_save_question_paper(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        name = str(payload.get("name", "")).strip()
        level = str(payload.get("level", "")).strip() or "UG"
        paper_id_value = str(payload.get("paperId", "")).strip() or paper_id()
        exam_title = str(payload.get("examTitle", "")).strip() or "Untitled ML question paper"
        subject = str(payload.get("subject", "")).strip() or "Machine Learning"
        question_text = str(payload.get("questionText", "")).strip()
        raw_questions = payload.get("questions", [])

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Login first to save question papers."})
            return

        if level not in VALID_LEVELS:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Select a valid academic level."})
            return

        questions = normalize_rubric_questions(raw_questions, level) if raw_questions else parse_question_paper_text(question_text, level)
        if not questions:
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "message": "Type or upload a numbered question paper so the system can build the rubric."},
            )
            return

        if not question_text:
            question_text = "\n\n".join(
                f"{question['questionNumber']}. {question['questionText']} ({int(question['marks']) if float(question['marks']).is_integer() else question['marks']} marks)"
                for question in questions
            )

        paper_record = {
            "paperId": paper_id_value,
            "email": email,
            "name": name,
            "level": level,
            "examTitle": exam_title,
            "subject": subject,
            "questionText": question_text,
            "questions": questions,
            "updatedAt": current_timestamp(),
        }

        replace_store_item(RUBRIC_STORE_PATH, paper_record, paper_id_value, "paperId")
        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Question paper saved successfully.",
                "paper": paper_record,
                "papers": [rubric_paper_summary(paper) for paper in sorted(load_rubric_papers(email), key=lambda item: int(item.get("updatedAt", 0) or 0), reverse=True)],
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

    def handle_submit_feedback(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        level = str(payload.get("level", "")).strip()
        feedback_type = str(payload.get("type", "")).strip() or "General feedback"
        message = str(payload.get("message", "")).strip()
        name = str(payload.get("name", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Login first to submit feedback."})
            return

        if not message:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Write your feedback first."})
            return

        append_store_item(FEEDBACK_STORE_PATH, {
            "name": name,
            "email": email,
            "level": level,
            "type": feedback_type,
            "message": message,
            "submittedAt": current_timestamp(),
        })

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Feedback submitted successfully.",
            },
        )

    def handle_evaluate_typed_answer(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        name = str(payload.get("name", "")).strip()
        level = str(payload.get("level", "")).strip() or "UG"
        question = str(payload.get("question", "")).strip()
        answer = str(payload.get("answer", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Login first to evaluate answers."})
            return

        if not question:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter the question first."})
            return

        if not answer:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Write your answer first."})
            return

        evaluation = evaluate_typed_answer(question, answer, level)
        append_store_item(EXAM_STORE_PATH, {
            "name": name,
            "email": email,
            "level": level,
            "question": question,
            "topic": evaluation["topic"],
            "score": evaluation["score"],
            "maxScore": evaluation["maxScore"],
            "submittedAt": current_timestamp(),
        })

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Typed answer evaluated.",
                "evaluation": evaluation,
            },
        )

    def handle_evaluate_upload_answer(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        name = str(payload.get("name", "")).strip()
        level = str(payload.get("level", "")).strip() or "UG"
        question = str(payload.get("question", "")).strip()
        file_name = str(payload.get("fileName", "")).strip()
        content_base64 = str(payload.get("contentBase64", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Login first to evaluate uploads."})
            return

        if not question:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Enter the question or topic reference first."})
            return

        if not file_name or not content_base64:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Upload a valid file first."})
            return

        try:
            file_path = decode_upload_payload(file_name, content_base64)
            extracted_text, source = extract_uploaded_answer_text(file_path)
            if extracted_text_score(extracted_text) < 35 and len(clean_extracted_text(extracted_text).split()) < 8:
                raise RuntimeError(
                    "OCR could not confidently read the answer text. Upload a clearer image/PDF scan or crop only the written answer area."
                )
            evaluation = evaluate_typed_answer(question, extracted_text, level)
        except Exception as exc:
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {
                    "ok": False,
                    "message": str(exc),
                },
            )
            return

        append_store_item(EXAM_STORE_PATH, {
            "name": name,
            "email": email,
            "level": level,
            "question": question,
            "topic": evaluation["topic"],
            "score": evaluation["score"],
            "maxScore": evaluation["maxScore"],
            "submittedAt": current_timestamp(),
            "mode": source,
        })

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Uploaded answer evaluated.",
                "evaluation": evaluation,
                "extractedText": extracted_text,
            },
        )

    def handle_evaluate_answer_sheet(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        name = str(payload.get("name", "")).strip()
        level = str(payload.get("level", "")).strip() or "UG"
        selected_paper_id = str(payload.get("questionPaperId", "")).strip()
        question_text_input = str(payload.get("questionText", "")).strip()
        question_file_name = str(payload.get("questionFileName", "")).strip()
        question_content_base64 = str(payload.get("questionContentBase64", "")).strip()
        answer_file_name = str(payload.get("answerFileName", "")).strip()
        answer_content_base64 = str(payload.get("answerContentBase64", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Login first to evaluate answer sheets."})
            return

        selected_paper = find_rubric_paper(email, selected_paper_id) if selected_paper_id else None

        if not selected_paper and not question_text_input and (not question_file_name or not question_content_base64):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "message": "Type the question paper, select a saved paper, or upload the question paper file first."},
            )
            return

        if not answer_file_name or not answer_content_base64:
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "message": "Upload the student's answer copy first."},
            )
            return

        try:
            question_text = question_text_input
            question_source = "typed-question-paper" if question_text_input else ""
            if selected_paper:
                question_text = str(selected_paper.get("questionText", "")).strip()
                if not question_text:
                    question_text = "\n\n".join(
                        f"{question['questionNumber']}. {question['questionText']} ({question['marks']} marks)"
                        for question in selected_paper.get("questions", [])
                    )
                question_source = "saved-question-paper"
            if not question_text:
                question_text, question_source = extract_uploaded_text(
                    question_file_name,
                    question_content_base64,
                    "question paper",
                )

            answer_text, answer_source = extract_uploaded_text(
                answer_file_name,
                answer_content_base64,
                "answer sheet",
            )

            sheet_result = evaluate_answer_sheet(question_text, answer_text, level, selected_paper.get("questions") if selected_paper else None)
        except Exception as exc:
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {
                    "ok": False,
                    "message": str(exc),
                },
            )
            return

        append_store_item(EXAM_STORE_PATH, {
            "name": name,
            "email": email,
            "level": level,
            "topic": "Answer Sheet Evaluation",
            "score": sheet_result["awardedMarks"],
            "maxScore": sheet_result["totalMarks"],
            "submittedAt": current_timestamp(),
            "mode": "answer-sheet",
            "grade": sheet_result["grade"],
        })

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Answer sheet evaluated successfully.",
                "sheetEvaluation": sheet_result,
                "questionText": question_text,
                "answerText": answer_text,
                "questionSource": question_source,
                "answerSource": answer_source,
                "questionPaperId": selected_paper_id,
            },
        )

    def handle_save_practice_result(self) -> None:
        try:
            payload = load_json(self)
        except json.JSONDecodeError:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid request body."})
            return

        email = str(payload.get("email", "")).strip().lower()
        name = str(payload.get("name", "")).strip()
        level = str(payload.get("level", "")).strip() or "UG"
        topic = str(payload.get("topic", "Machine Learning")).strip() or "Machine Learning"
        score = int(payload.get("score", 0) or 0)
        total = int(payload.get("total", 0) or 0)
        difficulty = str(payload.get("difficulty", "")).strip()

        if not email or "@" not in email:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Login first to save progress."})
            return

        if total <= 0:
            json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "Invalid practice result."})
            return

        append_store_item(PRACTICE_STORE_PATH, {
            "name": name,
            "email": email,
            "level": level,
            "topic": topic,
            "difficulty": difficulty,
            "score": score,
            "total": total,
            "submittedAt": current_timestamp(),
        })

        json_response(
            self,
            HTTPStatus.OK,
            {
                "ok": True,
                "message": "Practice result saved.",
                "progress": progress_payload(email, level),
            },
        )


def run() -> None:
    os.chdir(PROJECT_ROOT)
    host = os.getenv("EDU_AI_BIND_HOST", "")
    port_text = os.getenv("PORT", "").strip() or os.getenv("EDU_AI_PORT", "8000").strip()
    port = int(port_text or "8000")

    if not host:
        host = "0.0.0.0" if os.getenv("PORT") else "127.0.0.1"

    server = ThreadingHTTPServer((host, port), EduAIHandler)
    display_host = "127.0.0.1" if host == "0.0.0.0" else host
    print(f"Edu AI ML is running at http://{display_host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
