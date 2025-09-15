from prompting_and_structure.utils.file_and_parse_utils import get_last_json_as_dict, slugify, markdown_json
from prompting_and_structure.prompts.prompt import prompt_with_caching
from prompting_and_structure.structure import Assembly
from utils import *
from typing import List

# Check whether an assembly has any missing blocks
def check_missing_blocks(assembly: Assembly, assembly_dir):
    blockset = assembly.available_blocks_json
    # Create names for available blocks for tracking
    available_blocks = []
    available_blocks_numbered = []
    for obj in blockset:
        number_avail = obj["number_available"]
        for i in range(1, number_avail + 1):
            if 'cuboid' in obj['shape']:
                obj_name = f"{obj['dimensions']['x']}x{obj['dimensions']['y']}x{obj['dimensions']['z']}-{obj['shape']}"
                obj_name_num = f"{obj['dimensions']['x']}x{obj['dimensions']['y']}x{obj['dimensions']['z']}-{obj['shape']}_{i}"
            elif 'cylinder' in obj['shape']:
                obj_name = f"{obj['dimensions']['radius'] * 2}x{obj['dimensions']['radius'] * 2}x{obj['dimensions']['height']}-{obj['shape']}"
                obj_name_num = f"{obj['dimensions']['radius'] * 2}x{obj['dimensions']['radius'] * 2}x{obj['dimensions']['height']}-{obj['shape']}_{i}"

            available_blocks.append(obj_name)
            available_blocks_numbered.append(obj_name_num)
    all_available_dims = get_unique_dim_triplets(block_names=available_blocks)
    # Figure out correct JSON path based on assembly number
    if assembly.assembly_num == 0:
        structure_list = load_from_json(f"{assembly_dir}/initial_assembly_0/structure.json")
    else:
        structure_list = load_from_json(f"{assembly_dir}/replan_assembly_{assembly.assembly_num}/position_plan.json")

    missing_blocks = []
    blocks_moved = {}

    # For each pick and place action in the assembly plan
    for action_dict in structure_list:
        if action_dict["shape"] == 'cuboid':
            pick_obj_name = f"{action_dict['dimensions']['x']}x{action_dict['dimensions']['y']}x{action_dict['dimensions']['z']}-{action_dict['shape']}"
        elif action_dict["shape"] == 'cylinder':
            pick_obj_name = f"{action_dict['dimensions']['radius'] * 2}x{action_dict['dimensions']['radius'] * 2}x{action_dict['dimensions']['height']}-{action_dict['shape']}"

        # --- Handle dimension switches for cuboids ---
        if (pick_obj_name not in assembly.available_blocks_json) and ("cuboid" in pick_obj_name):
            these_dims = [action_dict['dimensions']['x'], action_dict['dimensions']['y'], action_dict['dimensions']['z']]
            for avail_dims in all_available_dims:
                if sorted(these_dims) == sorted(avail_dims):
                    pick_obj_name = f"{avail_dims[0]}x{avail_dims[1]}x{avail_dims[2]}-{action_dict['shape']}"
                    break

        # --- Handle multiple blocks of the same type ---
        if pick_obj_name in blocks_moved.keys():
            blocks_moved[pick_obj_name] += 1
            pick_obj_name = f"{pick_obj_name}_{blocks_moved[pick_obj_name]}"
        else:
            blocks_moved[pick_obj_name] = 1
            pick_obj_name = f"{pick_obj_name}_1"

        # --- Check if block is missing ---
        if pick_obj_name not in available_blocks_numbered:
            missing_blocks.append(pick_obj_name)

    # Store in Assembly object
    assembly.missing_blocks = missing_blocks



# Prompt for pairwise comparison for knockout based on semantic resemblance and stability
def make_selection_prompt(to_build, img1, img2):
    system_prompt = f"""
You are a critical visual evaluator of block assemblies. You specialise in choosing between a pair of provided images representing assembly plans based on stability under gravity and semantic resemblance to a target structure.
""".strip()
    user_prompt = [
        f"""
Describe the following image (image 1) which is meant to represent a {to_build} made from blocks. In your explanation, consider which key features of the intended object are represented, and whether the overall structure appears coherent and each block is stable under gravity if the blocks are placed as in the image and then allowed to move:
""".strip(),
        img1,
        f"""
Then, describe this second image (image 2) which represents a different version of a {to_build} made from blocks. Again, consider which key features of the intended object are represented, and whether the overall structure appears coherent and each block is stable under gravity if the blocks are placed as in the image and then allowed to move:
""",
        img2,
        f"""
Based on the images and your descriptions, choose either image 1 or 2 based on which image is more stable under gravity while balancing semantic resemblance to a {to_build}. Are both image 1 and image 2 stable under gravity? Rate a structure lower if overhangs are present or the blocks would become unstable under gravity, and never apply symmetry bias. 
For equally stable structures, choose the image that better resembles a {to_build}. For fully identical images, select either.

Answer in the following format where an answer of 0 indicates that image 1 better satisfies the specified criteria, and an answer of 1 indicates that image 2 better satisfies the specified criteria:
{markdown_json({"answer": 0})}
or
{markdown_json({"answer": 1})}
""".strip(),
    ]
    return system_prompt, user_prompt

# Recursively compares pairs of images in knockout format to select best final image
def select(to_build, image_ls, structure_dir, cur_iteration=0):
    def recursive_compare(remaining_images, compare_function):
        num_images = len(remaining_images)

        # Only one image remaining -> winner
        if num_images == 1:
            return remaining_images[0]

        if num_images % 2 == 1:
            remaining_images.append((None, -1))

        next_round = []
        for i in range(0, len(remaining_images), 2):
            img1, idx1 = remaining_images[i]
            img2, idx2 = remaining_images[i + 1]

            # If there's no second image, move the first image to the next round
            if img2 is None:
                winner = (img1, idx1)
            else:
                winner = compare_function(img1, img2, idx1, idx2)
                # Preserve the index of the winning image
                winner = (
                    (image_ls[idx1], idx1) if winner == 0 else (image_ls[idx2], idx2)
                )

            next_round.append(winner)

        return recursive_compare(next_round, compare_function)

    compare_function_calls = 0

    # Prompt GPT and return 0 if image 1 chosen, 1 if image 2 chosen
    def compare_function(to_build, img1, img2, idx1, idx2):
        nonlocal compare_function_calls
        compare_function_calls += 1

        to_build_slug = slugify(to_build)
        system_prompt, user_prompt = make_selection_prompt(to_build, img1, img2)

        response, main_context = prompt_with_caching(
            user_prompt,
            [],
            structure_dir,
            f"compare_{idx1}v{idx2}_" + to_build_slug,
            system_message=system_prompt,
            cache=False,
            i=cur_iteration,
        )
        try:
            json_output = get_last_json_as_dict(response)
        except:
            json_output = {"answer": 0}
        if json_output == None: json_output = {"answer": 0}

        return json_output["answer"]

    image_list_with_indices = [(img, idx) for idx, img in enumerate(image_ls)]

    final_img, idx = recursive_compare(
        image_list_with_indices,
        compare_function=lambda x, y, a, b: compare_function(to_build, x, y, a, b),
    )
    return idx, final_img

def get_best_assembly(assemblies: List[Assembly]):
    # Disqualify any assemblies with missing blocks
    top_assemblies = [x for x in assemblies if not x.missing_blocks]
    top_assembly_idx = [a.assembly_num for a in top_assemblies]

    print("Assemblies with no missing blocks:")
    for a in top_assemblies:
        print(a.assembly_num)

    if len(top_assemblies) == 0:
        print("no viable assembly found")
        return None
    if len(top_assemblies) == 1:
        return top_assemblies[0]

    to_build, structure_directory = (
        top_assemblies[0].to_build,
        top_assemblies[0].structure_directory,
    )

    # Pairwise knockout on remaining assemblies
    image_ls = [a.isometric_image for a in top_assemblies]
    idx, best_img = select(to_build, image_ls, structure_dir=structure_directory)

    return top_assemblies[idx]
