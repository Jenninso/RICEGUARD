from pathlib import Path

from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models import Treatment, User
from backend.authentication.security import hash_password

settings = get_settings()

DISEASE_SEED = [
    {
        "name": "Rice Blast",
        "slug": "rice_blast",
        "description": "A fungal disease caused by Magnaporthe oryzae that produces spindle-shaped leaf lesions.",
        "symptoms": "Spindle-shaped spots with gray or white centers and brown margins; lesions may enlarge and kill leaf tissue.",
        "severity_info": "Can reduce yield substantially when leaf and panicle infections are widespread.",
        "prevention": "Use resistant varieties where available, avoid excessive nitrogen, and keep fields well monitored.",
    },
    {
        "name": "Bacterial Leaf Blight",
        "slug": "bacterial_leaf_blight",
        "description": "A bacterial disease that starts as water-soaked lesions at leaf edges and moves inward.",
        "symptoms": "Yellow to white lesions along leaf margins, drying of leaf tips, and wavy lesion borders.",
        "severity_info": "Severe outbreaks can blight large portions of the canopy.",
        "prevention": "Use clean seed, resistant varieties, and avoid moving water or tools from infected fields.",
    },
    {
        "name": "Brown Spot",
        "slug": "brown_spot",
        "description": "A fungal disease often associated with nutrient stress and poor seed quality.",
        "symptoms": "Circular or oval brown spots with gray centers on leaves and grains.",
        "severity_info": "Usually moderate, but can become serious in nutrient-deficient fields.",
        "prevention": "Balanced fertilization, good seed quality, and field sanitation.",
    },
    {
        "name": "Sheath Blight",
        "slug": "sheath_blight",
        "description": "A fungal disease that attacks leaf sheaths, especially in dense, humid canopies.",
        "symptoms": "Oval, gray-green to brown lesions on sheaths that may progress to leaves.",
        "severity_info": "Can lodge plants and reduce grain filling in dense plantings.",
        "prevention": "Avoid overly dense planting, manage nitrogen, and improve air movement.",
    },
]

INSECT_SEED = [
    {
        "name": "Rice Bug Damage",
        "slug": "rice_bug_damage",
        "description": "Damage from rice bugs feeding on developing grains and plant tissues.",
        "damage_symptoms": "Discolored or empty grains, feeding marks, and weakened panicles.",
        "prevention": "Regular field monitoring, weed management, and timely cultural control.",
    },
    {
        "name": "Leaf Folder Damage",
        "slug": "leaf_folder_damage",
        "description": "Larvae fold leaves and feed on green tissue, reducing photosynthetic area.",
        "damage_symptoms": "Longitudinal white streaks, folded leaves, and reduced canopy greenness.",
        "prevention": "Scout regularly and conserve natural enemies through careful crop management.",
    },
    {
        "name": "Stem Borer Damage",
        "slug": "stem_borer_damage",
        "description": "Larvae bore into stems, causing deadhearts or whiteheads.",
        "damage_symptoms": "Dead tillers, white empty panicles, and bored stems.",
        "prevention": "Synchronous planting, stubble management, and field monitoring.",
    },
    {
        "name": "Planthopper Damage",
        "slug": "planthopper_damage",
        "description": "Sucking insects that can cause hopperburn and transmit viruses.",
        "damage_symptoms": "Yellowing, drying patches (hopperburn), and sooty mold from honeydew.",
        "prevention": "Avoid excessive nitrogen, maintain field hygiene, and monitor hotspots.",
    },
    {
        "name": "Armyworm Damage",
        "slug": "armyworm_damage",
        "description": "Caterpillars that skeletonize or consume leaves, sometimes in outbreaks.",
        "damage_symptoms": "Chewed leaves, defoliation, and visible larvae on foliage.",
        "prevention": "Frequent scouting and timely cultural or locally approved management.",
    },
]


def slugify(value: str) -> str:
    return value.lower().replace(" / ", "_").replace(" ", "_")


def seed_knowledge(db: Session) -> None:
    from backend.models import Disease, Insect

    if db.query(Disease).count() == 0:
        for item in DISEASE_SEED:
            db.add(Disease(**item))
        db.flush()
    if db.query(Insect).count() == 0:
        for item in INSECT_SEED:
            db.add(Insect(**item))
        db.flush()

    if db.query(Treatment).count() == 0:
        healthy = Treatment(
            target_type="HEALTHY",
            target_id=None,
            title="Healthy Rice Management",
            description="No disease or insect damage was identified with sufficient confidence.",
            management="Continue routine monitoring, maintain balanced nutrition, and keep records of field conditions.",
            prevention="Scout regularly and remove weeds that may harbor pests.",
            warning="A healthy result does not guarantee that nearby plants are unaffected.",
        )
        unknown = Treatment(
            target_type="UNKNOWN",
            target_id=None,
            title="Unable to Confidently Identify",
            description="The image was unclear or the model confidence was below the configured threshold.",
            management="Capture a clearer, well-lit close-up of the affected leaf or plant and analyze again.",
            prevention="Avoid blurry, distant, or mixed-background photos.",
            warning="Do not apply any treatment based on an uncertain identification. Consult an agricultural professional if symptoms persist.",
        )
        db.add_all([healthy, unknown])
        db.flush()

        diseases = db.query(Disease).all()
        for disease in diseases:
            db.add(
                Treatment(
                    target_type="DISEASE",
                    target_id=disease.id,
                    title=f"{disease.name} Management Guidance",
                    description=disease.description,
                    management=(
                        "Remove severely infected leaves where practical. Improve field sanitation and management. "
                        "Monitor nearby plants for additional symptoms. Follow locally approved agricultural recommendations."
                    ),
                    prevention=disease.prevention,
                    warning="This is decision-support information, not a pesticide prescription or a substitute for professional diagnosis.",
                )
            )
        insects = db.query(Insect).all()
        for insect in insects:
            db.add(
                Treatment(
                    target_type="INSECT",
                    target_id=insect.id,
                    title=f"{insect.name} Management Guidance",
                    description=insect.description,
                    management=(
                        "Confirm insect activity in the field, protect natural enemies, and use cultural practices first. "
                        "Follow locally approved agricultural guidance if population thresholds are exceeded."
                    ),
                    prevention=insect.prevention,
                    warning="This is decision-support information. Confirm pest identity and follow local agricultural recommendations.",
                )
            )


def seed_admin(db: Session) -> None:
    existing = db.query(User).filter(User.username == settings.admin_username).first()
    if existing:
        return
    db.add(
        User(
            full_name=settings.admin_full_name,
            username=settings.admin_username,
            email=settings.admin_email,
            password_hash=hash_password(settings.admin_password),
            role="ADMIN",
            status="ACTIVE",
        )
    )


def seed_demo_users_and_devices(db: Session) -> None:
    from backend.models import Device, Sensor, User

    if not db.query(User).filter(User.username == "farmer").first():
        db.add(
            User(
                full_name="Sample Farmer",
                username="farmer",
                email="farmer@riceguard.local",
                password_hash=hash_password("Farmer123!"),
                role="FARMER",
                status="ACTIVE",
            )
        )
    if not db.query(User).filter(User.username == "agristaff").first():
        db.add(
            User(
                full_name="Agricultural Staff",
                username="agristaff",
                email="staff@riceguard.local",
                password_hash=hash_password("Staff1234!"),
                role="AGRICULTURAL_STAFF",
                status="ACTIVE",
            )
        )
    if not db.query(Device).filter(Device.device_code == "ESP32-CAM-001").first():
        device = Device(
            device_code="ESP32-CAM-001",
            device_name="Rice Field Camera 1",
            location="Demo paddy field",
            ip_address="192.168.1.50",
            status="OFFLINE",
        )
        db.add(device)
        db.flush()
        db.add(
            Sensor(device_id=device.id, sensor_type="CAMERA", sensor_name="ESP32-CAM", status="STANDBY"),
        )
    if not db.query(Device).filter(Device.device_code == "ESP32-SENSOR-001").first():
        sensor_device = Device(
            device_code="ESP32-SENSOR-001",
            device_name="Rice Field Sensor Node",
            location="Demo paddy field",
            ip_address="192.168.1.51",
            status="OFFLINE",
        )
        db.add(sensor_device)
        db.flush()
        db.add_all(
            [
                Sensor(device_id=sensor_device.id, sensor_type="INSECT", sensor_name="Insect Activity Sensor", status="NORMAL"),
                Sensor(device_id=sensor_device.id, sensor_type="PIR", sensor_name="PIR Motion Sensor", status="NORMAL"),
            ]
        )


def initialize_data(db: Session) -> None:
    seed_admin(db)
    seed_knowledge(db)
    seed_demo_users_and_devices(db)
    db.commit()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
