# FoodBridge MVP

**FoodBridge** is a web application developed as part of the **SWE6301 Agile Programming** module.

The application aims to reduce food waste by connecting supermarkets, restaurants, cafés, and other food donors with charities and organisations that can collect and redistribute surplus food.

FoodBridge is developed collaboratively using **Scrum**, with incremental implementation, testing, code reviews, and continuous integration through GitHub Pull Requests.

## 1. Project Objectives

The main objectives of FoodBridge are to:

- Reduce food waste by making surplus food available for redistribution.
- Allow donors to create and manage food listings.
- Allow recipients to browse available food and submit collection requests.
- Support the acceptance, rejection, and confirmation of food requests.
- Track the status of food donations throughout their lifecycle.
- Apply role-based access control to protect user information and actions.
- Deliver a functional Minimum Viable Product (MVP) through Agile development.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django 6.1.2 | Web application framework |
| SQLite | Development database |
| HTML and CSS | User interface |
| Django Test Framework | Automated testing |
| Git | Version control |
| GitHub | Repository management, Pull Requests, and code reviews |
| Jira | Scrum planning, task tracking, and risk management |

## 3. User Roles

FoodBridge supports two main user roles.

### Donor

Donors can:

- Register and log in.
- Access a role-specific dashboard.
- Create food listings.
- View, edit, and delete their own listings.
- View food requests received from recipients.
- Accept or reject pending requests.
- Review collection confirmations.
- Mark eligible donations as completed.

### Recipient

Recipients can:

- Register and log in.
- Access a role-specific dashboard.
- Browse available food listings.
- Submit requests for available food.
- View their submitted requests and their statuses.
- Confirm food collection when permitted by the application workflow.

Access to protected functionality is restricted according to the authenticated user's role.

## 4. Implemented Features

### Sprint 1 — Project Foundation and Authentication

Sprint 1 established the initial application structure and authentication functionality.

Implemented features include:

- Django project setup.
- Custom User model.
- User registration and login.
- Donor and Recipient roles.
- Role-based dashboard routing.
- User logout.
- Authentication and access-control testing.
- GitHub repository and collaborative development workflow.

**Status: Completed**

### Sprint 2 — Food Listing Management

Sprint 2 introduced the core food listing functionality.

Implemented features include:

- Food listing creation.
- Food listing browsing.
- Donor-specific listing management.
- Editing and deleting food listings.
- Quantity and collection deadline validation.
- Listing availability status management.
- Automated tests for listing workflows.

**Status: Completed**

### Sprint 3 / Sprint 4 — Food Request and Collection Workflow

The subsequent development work introduced and integrated the food request lifecycle.

Implemented features include:

- Recipients requesting available food listings.
- Donors viewing requests for their own listings.
- Donors accepting or rejecting pending requests.
- Recipients viewing their submitted requests.
- Collection confirmation.
- Marking donations as completed.
- Preventing duplicate active requests.
- Restricting unauthorised actions.
- Preventing requests and collection actions after relevant deadlines.
- Automatically marking eligible overdue listings as expired when relevant application operations are accessed.
- Preserving completed donations from incorrect expiration updates.
- Automated workflow, acceptance, and regression testing.

**Status: Completed through Sprint 4**

## 5. Sprint 5 — MVP Completion and Stabilisation

Sprint 5 focuses on completing and stabilising the application before the final demonstration.

Planned work includes:

- FB-21 — Donation History.
- FB-22 — Dashboard Improvements.
- FB-23 — Sprint 4 Testing and Regression Tests.
- FB-32 — Search and Filter Available Food Listings.
- FB-33 — Cancel Food Request.
- FB-35 — Basic Admin Oversight and Donation Reporting.
- FB-36 — Fix missing navigation link to Received Food Requests.
- FB-37 — Fix duplicate success message on My Food Listings.

**Status: In Progress**

These features will be documented as completed only after implementation, integration, and verification.

## 6. Installation and Setup

### Prerequisites

- Python installed.
- Git installed.
- A terminal or command-line environment.

### Step 1 — Clone the repository

```bash
git clone https://github.com/AdrianUrsulica/foodbridge-mvp.git
cd foodbridge-mvp
```

### Step 2 — Create a virtual environment

```bash
python -m venv .venv
```

### Step 3 — Activate the virtual environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 4 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 5 — Apply database migrations

```bash
python manage.py migrate
```

### Step 6 — Start the development server

```bash
python manage.py runserver
```

Open the application at:

`http://127.0.0.1:8000/`

## 7. Automated Testing

FoodBridge uses Django's automated testing framework to verify application functionality and reduce regression risks.

The test suite covers areas including:

- Authentication and role-based access.
- Food listing creation, editing, and deletion.
- Input validation.
- Food request submission.
- Duplicate request prevention.
- Request acceptance and rejection.
- Collection confirmation.
- Donation completion.
- Listing expiration.
- Unauthorised access prevention.
- Integration and regression scenarios.

To run the complete test suite:

```bash
python manage.py test
```

To run Django system checks:

```bash
python manage.py check
```

### Latest Verified Test Result

Following Sprint 4 integration and the final donor dashboard Pull Request:

**174 automated tests passed successfully.**

This result represents the verified state of the application after Sprint 4 and will be updated following Sprint 5.

## 8. Agile Development Process

FoodBridge is developed using Scrum.

The development process includes:

- Sprint planning.
- User stories and acceptance criteria.
- Jira task allocation.
- Story point estimation.
- Feature development in separate Git branches.
- Pull Request reviews.
- Automated and manual testing.
- Defect tracking.
- Sprint reviews and retrospectives.
- Agile risk management.

Jira is used to track sprint progress, priorities, dependencies, and identified risks.

GitHub provides evidence of incremental development, code reviews, conflict resolution, and integration.

## 9. Git Workflow

Development should not be performed directly on the `main` branch.

Team members follow this workflow:

1. Update the local `main` branch.
2. Create a separate branch for the assigned Jira issue.
3. Implement and test the required functionality.
4. Commit changes using clear, descriptive messages.
5. Push the branch to GitHub.
6. Open a Pull Request targeting `main`.
7. Request a review from another team member.
8. Resolve review feedback and merge conflicts when necessary.
9. Merge approved changes after appropriate verification.
10. Run regression tests following integration.

Branch names should identify the relevant Jira task.

## 10. Project Structure

The main project components include:

- `accounts/` — Authentication, custom user model, and role-specific views.
- `core/` — Food listings, food requests, collection workflows, and application tests.
- `templates/` — Django HTML templates.
- `static/` — Application styling and static assets.
- `foodbridge/` — Django project configuration.
- `docs/testing/` — Testing evidence and supporting documentation.
- `manage.py` — Django management commands.
- `requirements.txt` — Python dependencies.

## 11. Security and Repository Guidelines

Do not commit local or sensitive files such as:

- `.venv/`
- `db.sqlite3`
- `.env`
- `__pycache__/`

These should remain excluded through `.gitignore`.

When new Python packages are introduced, update `requirements.txt` so that all team members can install consistent dependencies.

## 12. Team Collaboration

FoodBridge is a group project developed by four team members:

- Adrian Ursulica
- Andrei
- Laur
- Bogdan

Development responsibilities are distributed through Jira, with each member contributing to assigned tasks and participating in the collaborative development process.

Changes are reviewed and integrated through GitHub Pull Requests.

Testing evidence, issue history, and repository activity support the documentation of the project's Agile development process.

## 13. Project Status

**Sprint 4: Completed**

**Sprint 5: In Progress**

**Latest verified automated test result: 174 tests passed**

The current priority is to complete the remaining MVP functionality, resolve identified defects, and perform final regression testing before the project demonstration.

---

*Developed for SWE6301 Agile Programming — Academic Year 2026–2027.*