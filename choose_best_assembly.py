from prompting_and_structure.pipelines.bracket_selection import get_best_assembly, check_missing_blocks
from prompting_and_structure.pybullet.place_blocks_in_json import init_pybullet
from prompting_and_structure.utils.file_and_parse_utils import write_error
from prompting_and_structure.utils.assembly_utils import store_assembly


import pickle
import dotenv
from PIL import Image
import os

# Load all 10 assemblies, check each for missing blocks, and choose the best one using  pairwise knockout
def load_and_select_assembly(assembly_dir, max_iters):
    dotenv.load_dotenv()
    assemblies = []

    for iter in range(max_iters):
        with open(f"{assembly_dir}/assembly_obj_{iter}.pkl", "rb") as input_file:
            assembly = pickle.load(input_file)

        last_dir = os.path.basename(os.path.normpath(assembly_dir))
        img_path = os.path.join(assembly_dir, f"{last_dir}_pp_{iter}.png")
        if os.path.exists(img_path):
            img = Image.open(os.path.join(img_path))
        else:
            img = Image.open(os.path.join(assembly_dir, f"{last_dir}_{iter}.png"))
        assembly.isometric_image = img

        # Check for missing blocks in each assembly plan, store list of missing blocks in Assembly object
        check_missing_blocks(assembly, assembly_dir)
        assemblies.append(assembly)

    init_pybullet(gui=False)

    # Pairwise knockout to select best assembly
    best_assembly = get_best_assembly(assemblies)

    if best_assembly is None:
        write_error(
            f"{assemblies[0].structure_directory}/error.txt",
            "best_assembly is None, could mean all designs are unstable",
        )
        
    print("Chosen assembly: ", best_assembly.assembly_num)
    return best_assembly

# Usage
if __name__ == "__main__":
    assembly_dir = "./gpt_caching/burger/"

    best_assembly = load_and_select_assembly(assembly_dir=assembly_dir,max_iters=10)
    store_assembly(assembly=best_assembly, seq_iter=best_assembly.assembly_num, best=True)